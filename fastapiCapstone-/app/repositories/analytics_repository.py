from datetime import timezone

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db_models import AlertRecord, DeviceRecord
from app.models import (
	DeviceAlertCount,
	DeviceAnalyticsResponse,
	DeviceStatusCount,
	DeviceTypeCount,
	LatestDeviceAlert,
)


def get_device_analytics(session: Session) -> DeviceAnalyticsResponse:
	total_devices = session.scalar(select(func.count()).select_from(DeviceRecord)) or 0

	status_rows = session.execute(
		select(DeviceRecord.status, func.count(DeviceRecord.id))
		.where(
			and_(
				DeviceRecord.status.is_not(None),
				or_(
					DeviceRecord.status == "online",
					DeviceRecord.status == "offline",
				),
			)
		)
		.group_by(DeviceRecord.status)
		.order_by(DeviceRecord.status)
	).all()
	status_counts = {status: count for status, count in status_rows}
	devices_by_status = [
		DeviceStatusCount(status=status, count=count)
		for status, count in status_rows
	]

	type_rows = session.execute(
		select(DeviceRecord.device_type, func.count(DeviceRecord.id))
		.group_by(DeviceRecord.device_type)
		.order_by(DeviceRecord.device_type)
	).all()

	devices_by_type = [
		DeviceTypeCount(device_type=device_type, count=count)
		for device_type, count in type_rows
	]

	total_alerts = session.scalar(select(func.count()).select_from(AlertRecord)) or 0
	alert_count_rows = session.execute(
		select(
			DeviceRecord.device_id,
			DeviceRecord.name,
			func.count(AlertRecord.id).label("alert_count"),
		)
		.outerjoin(AlertRecord, AlertRecord.device_id == DeviceRecord.device_id)
		.group_by(DeviceRecord.id, DeviceRecord.device_id, DeviceRecord.name)
		.order_by(DeviceRecord.id)
	).all()
	alert_counts_per_device = [
		DeviceAlertCount(
			device_id=device_id,
			device_name=device_name,
			alert_count=alert_count,
		)
		for device_id, device_name, alert_count in alert_count_rows
	]

	repeated_alert_rows = session.execute(
		select(
			DeviceRecord.device_id,
			DeviceRecord.name,
			func.count(AlertRecord.id).label("alert_count"),
		)
		.join(AlertRecord, AlertRecord.device_id == DeviceRecord.device_id)
		.group_by(DeviceRecord.id, DeviceRecord.device_id, DeviceRecord.name)
		.having(func.count(AlertRecord.id) >= 2)
		.order_by(func.count(AlertRecord.id).desc(), DeviceRecord.id)
	).all()
	repeated_alert_devices = [
		DeviceAlertCount(
			device_id=device_id,
			device_name=device_name,
			alert_count=alert_count,
		)
		for device_id, device_name, alert_count in repeated_alert_rows
	]

	latest_alert_subquery = (
		select(
			AlertRecord.id.label("alert_id"),
			func.row_number()
			.over(
				partition_by=AlertRecord.device_id,
				order_by=(AlertRecord.timestamp.desc(), AlertRecord.id.desc()),
			)
			.label("row_number"),
		)
		.subquery()
	)
	latest_alert_rows = session.execute(
		select(
			AlertRecord.id,
			AlertRecord.device_id,
			DeviceRecord.name,
			AlertRecord.message,
			AlertRecord.timestamp,
		)
		.join(latest_alert_subquery, latest_alert_subquery.c.alert_id == AlertRecord.id)
		.join(DeviceRecord, DeviceRecord.device_id == AlertRecord.device_id)
		.where(latest_alert_subquery.c.row_number == 1)
		.order_by(AlertRecord.timestamp.desc(), AlertRecord.id.desc())
	).all()
	latest_alerts = []
	for alert_id, device_id, device_name, message, timestamp in latest_alert_rows:
		if timestamp.tzinfo is None:
			timestamp = timestamp.replace(tzinfo=timezone.utc)
		else:
			timestamp = timestamp.astimezone(timezone.utc)
		latest_alerts.append(
			LatestDeviceAlert(
				alert_id=alert_id,
				device_id=device_id,
				device_name=device_name,
				message=message,
				timestamp=timestamp,
			)
		)

	return DeviceAnalyticsResponse(
		total_devices=total_devices,
		online_count=status_counts.get("online", 0),
		offline_count=status_counts.get("offline", 0),
		devices_by_type=devices_by_type,
		devices_by_status=devices_by_status,
		total_alerts=total_alerts,
		alert_counts_per_device=alert_counts_per_device,
		repeated_alert_devices=repeated_alert_devices,
		latest_alerts=latest_alerts,
	)