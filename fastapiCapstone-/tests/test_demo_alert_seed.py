from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.db_models import AlertRecord, DeviceRecord
from app.repositories.analytics_repository import get_device_analytics
from examples.seed_demo_alerts import (
	DEMO_MARKER,
	remove_demo_alerts,
	seed_demo_alerts,
)


@pytest.fixture
def session():
	engine = create_engine(
		"sqlite://",
		connect_args={"check_same_thread": False},
		poolclass=StaticPool,
	)
	Base.metadata.create_all(engine)
	with Session(engine) as test_session:
		test_session.add_all(
			[
				DeviceRecord(
					device_id="RTR-106",
					name="Demo router",
					device_type="router",
					ip_address="192.168.1.10",
					status="offline",
				),
				DeviceRecord(
					device_id="SWT-201",
					name="Demo switch",
					device_type="switch",
					ip_address="192.168.1.11",
					status="online",
				),
			]
		)
		test_session.add(
			AlertRecord(
				device_id="RTR-106",
				message="Existing operator alert",
				timestamp=datetime(2026, 12, 1, tzinfo=timezone.utc),
			)
		)
		test_session.commit()
		yield test_session
	engine.dispose()


def test_demo_seed_is_idempotent_and_cleanup_preserves_other_alerts(session) -> None:
	first_ids = seed_demo_alerts(session)
	assert len(first_ids) == 3

	result = get_device_analytics(session)
	assert result.total_alerts == 4
	assert [(row.device_id, row.alert_count) for row in result.repeated_alert_devices] == [
		("RTR-106", 3)
	]
	assert [alert.message for alert in result.latest_alerts] == [
		f"{DEMO_MARKER} router uplink retry threshold exceeded",
		f"{DEMO_MARKER} switch port recovery observed",
	]

	second_ids = seed_demo_alerts(session)
	assert second_ids == []
	assert session.scalar(select(func.count()).select_from(AlertRecord)) == 4

	deleted_ids = remove_demo_alerts(session)
	assert set(deleted_ids) == set(first_ids)
	remaining_alerts = session.scalars(select(AlertRecord)).all()
	assert [(alert.device_id, alert.message) for alert in remaining_alerts] == [
		("RTR-106", "Existing operator alert")
	]
	assert session.scalar(select(func.count()).select_from(DeviceRecord)) == 2


def test_demo_seed_requires_existing_devices_and_writes_nothing(session) -> None:
	session.query(DeviceRecord).filter(DeviceRecord.device_id == "SWT-201").delete()
	session.commit()

	with pytest.raises(ValueError, match="SWT-201"):
		seed_demo_alerts(session)

	assert session.scalar(select(func.count()).select_from(AlertRecord)) == 1