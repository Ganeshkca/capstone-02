from collections.abc import Callable
from datetime import timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db_models import AlertRecord, DeviceRecord
from app.models import AlertResponse, DeviceResponse, DeviceStatus, StatusUpdate


class SQLiteDeviceRepository:
	def __init__(self, session_factory: Callable[[], Session]) -> None:
		self._session_factory = session_factory

	@staticmethod
	def _device_response(record: DeviceRecord) -> DeviceResponse:
		return DeviceResponse(
			device_id=record.device_id,
			name=record.name,
			device_type=record.device_type,
			ip_address=record.ip_address,
			status=record.status,
		)

	@staticmethod
	def _alert_response(record: AlertRecord) -> AlertResponse:
		timestamp = record.timestamp
		if timestamp.tzinfo is None:
			timestamp = timestamp.replace(tzinfo=timezone.utc)
		else:
			timestamp = timestamp.astimezone(timezone.utc)
		return AlertResponse(
			device_id=record.device_id,
			message=record.message,
			timestamp=timestamp,
		)

	def add_device(self, device: DeviceResponse) -> DeviceResponse:
		with self._session_factory() as session:
			record = DeviceRecord(
				device_id=device.device_id,
				name=device.name,
				device_type=device.device_type,
				ip_address=str(device.ip_address),
				status=device.status,
			)
			session.add(record)
			session.commit()
			session.refresh(record)
			return self._device_response(record)

	def list_devices(self) -> list[DeviceResponse]:
		with self._session_factory() as session:
			records = session.scalars(select(DeviceRecord).order_by(DeviceRecord.id)).all()
			return [self._device_response(record) for record in records]

	def get_device(self, device_id: str) -> DeviceResponse | None:
		with self._session_factory() as session:
			record = session.scalar(
				select(DeviceRecord).where(DeviceRecord.device_id == device_id)
			)
			return self._device_response(record) if record is not None else None

	def update_status(
		self, device_id: str, status: DeviceStatus | StatusUpdate
	) -> DeviceResponse | None:
		status_value = status.status if isinstance(status, StatusUpdate) else status
		with self._session_factory() as session:
			record = session.scalar(
				select(DeviceRecord).where(DeviceRecord.device_id == device_id)
			)
			if record is None:
				return None
			record.status = status_value
			session.commit()
			session.refresh(record)
			return self._device_response(record)

	def save_alert(self, alert: AlertResponse) -> AlertResponse:
		timestamp = alert.timestamp
		if timestamp.tzinfo is not None:
			timestamp = timestamp.astimezone(timezone.utc).replace(tzinfo=None)
		with self._session_factory() as session:
			record = AlertRecord(
				device_id=alert.device_id,
				message=alert.message,
				timestamp=timestamp,
			)
			session.add(record)
			session.commit()
			session.refresh(record)
			return self._alert_response(record)

	def list_alerts(self) -> list[AlertResponse]:
		with self._session_factory() as session:
			records = session.scalars(select(AlertRecord).order_by(AlertRecord.id)).all()
			return [self._alert_response(record) for record in records]