import argparse
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.db_models import AlertRecord, DeviceRecord


DEMO_MARKER = "[DEMO: HANDS-ON 7 STEP 4]"
DEMO_ALERTS = (
	(
		"RTR-106",
		f"{DEMO_MARKER} router uplink timeout detected",
		datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc),
	),
	(
		"RTR-106",
		f"{DEMO_MARKER} router uplink retry threshold exceeded",
		datetime(2026, 12, 3, 8, 5, tzinfo=timezone.utc),
	),
	(
		"SWT-201",
		f"{DEMO_MARKER} switch port recovery observed",
		datetime(2026, 12, 3, 8, 3, tzinfo=timezone.utc),
	),
)


def seed_demo_alerts(session: Session) -> list[int]:
	device_ids = {device_id for device_id, _, _ in DEMO_ALERTS}
	existing_devices = set(
		session.scalars(
			select(DeviceRecord.device_id).where(DeviceRecord.device_id.in_(device_ids))
		).all()
	)
	missing_devices = device_ids - existing_devices
	if missing_devices:
		missing = ", ".join(sorted(missing_devices))
		raise ValueError(f"Required demo devices do not exist: {missing}")

	inserted_ids = []
	for device_id, message, timestamp in DEMO_ALERTS:
		existing_id = session.scalar(
			select(AlertRecord.id).where(
				AlertRecord.device_id == device_id,
				AlertRecord.message == message,
			)
		)
		if existing_id is not None:
			continue

		alert = AlertRecord(
			device_id=device_id,
			message=message,
			timestamp=timestamp,
		)
		session.add(alert)
		session.flush()
		inserted_ids.append(alert.id)

	session.commit()
	return inserted_ids


def remove_demo_alerts(session: Session) -> list[int]:
	demo_alerts = session.scalars(
		select(AlertRecord).where(AlertRecord.message.startswith(DEMO_MARKER))
	).all()
	deleted_ids = [alert.id for alert in demo_alerts]
	for alert in demo_alerts:
		session.delete(alert)
	session.commit()
	return deleted_ids


def main() -> None:
	parser = argparse.ArgumentParser(description="Seed or remove Step 4 demo alerts.")
	parser.add_argument(
		"--cleanup",
		action="store_true",
		help="remove only alerts marked with the Step 4 demo prefix",
	)
	args = parser.parse_args()

	with SessionLocal() as session:
		if args.cleanup:
			alert_ids = remove_demo_alerts(session)
			print(f"Removed {len(alert_ids)} demo alerts: {alert_ids}")
		else:
			alert_ids = seed_demo_alerts(session)
			print(f"Added {len(alert_ids)} demo alerts: {alert_ids}")


if __name__ == "__main__":
	main()