from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_database_session
from app.db.models import UserRow
from app.db_models import AlertRecord, DeviceRecord
from app.dependencies import get_device_repository
from app.main import app
from app.repositories.analytics_repository import get_device_analytics
from app.repositories.sqlite_device_repository import SQLiteDeviceRepository
from app.security import create_access_token, hash_password, user_token_version


@pytest.fixture
def session_factory():
	engine = create_engine(
		"sqlite://",
		connect_args={"check_same_thread": False},
		poolclass=StaticPool,
	)
	Base.metadata.create_all(engine)
	factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
	yield factory
	engine.dispose()


def admin_headers(session_factory) -> dict[str, str]:
	with session_factory() as session:
		user = UserRow(username="analytics-admin", hashed_password=hash_password("test-password"), role="admin")
		session.add(user)
		session.commit()
		return {"Authorization": f"Bearer {create_access_token(str(user.id), user_token_version(user))}"}


def seed_analytics_data(session) -> None:
	devices = [
		DeviceRecord(
			device_id="router-01",
			name="Main router",
			device_type="router",
			ip_address="192.168.1.1",
			status="online",
		),
		DeviceRecord(
			device_id="switch-01",
			name="Core switch",
			device_type="switch",
			ip_address="192.168.1.2",
			status="offline",
		),
		DeviceRecord(
			device_id="server-01",
			name="Metrics server",
			device_type="server",
			ip_address="192.168.1.3",
			status="online",
		),
	]
	session.add_all(devices)
	session.flush()
	base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
	session.add_all(
		[
			AlertRecord(
				device_id="router-01",
				message="First router alert",
				timestamp=base_time,
			),
			AlertRecord(
				device_id="router-01",
				message="Latest router alert",
				timestamp=base_time + timedelta(days=2),
			),
			AlertRecord(
				device_id="switch-01",
				message="Switch alert",
				timestamp=base_time + timedelta(days=1),
			),
		]
	)
	session.commit()


def test_grouped_device_totals(session_factory) -> None:
	with session_factory() as session:
		seed_analytics_data(session)
		result = get_device_analytics(session)

	assert result.total_devices == 3
	assert result.online_count == 2
	assert result.offline_count == 1
	assert [(row.device_type, row.count) for row in result.devices_by_type] == [
		("router", 1),
		("server", 1),
		("switch", 1),
	]
	assert [(row.status, row.count) for row in result.devices_by_status] == [
		("offline", 1),
		("online", 2),
	]


def test_left_join_includes_devices_without_alerts(session_factory) -> None:
	with session_factory() as session:
		seed_analytics_data(session)
		result = get_device_analytics(session)

	assert result.total_alerts == 3
	assert [(row.device_id, row.alert_count) for row in result.alert_counts_per_device] == [
		("router-01", 2),
		("switch-01", 1),
		("server-01", 0),
	]


def test_repeated_alerts_include_only_devices_with_multiple_alerts(session_factory) -> None:
	with session_factory() as session:
		seed_analytics_data(session)
		result = get_device_analytics(session)

	assert [(row.device_id, row.alert_count) for row in result.repeated_alert_devices] == [
		("router-01", 2)
	]


def test_latest_alert_subquery_returns_latest_alert_per_device(session_factory) -> None:
	with session_factory() as session:
		seed_analytics_data(session)
		result = get_device_analytics(session)

	assert [(row.device_id, row.message) for row in result.latest_alerts] == [
		("router-01", "Latest router alert"),
		("switch-01", "Switch alert"),
	]


def test_empty_database_returns_zero_counts_and_empty_lists(session_factory) -> None:
	with session_factory() as session:
		result = get_device_analytics(session)

	assert result.total_devices == 0
	assert result.online_count == 0
	assert result.offline_count == 0
	assert result.total_alerts == 0
	assert result.devices_by_type == []
	assert result.devices_by_status == []
	assert result.alert_counts_per_device == []
	assert result.repeated_alert_devices == []
	assert result.latest_alerts == []


def test_analytics_endpoint_returns_json_contract(session_factory) -> None:
	with session_factory() as session:
		seed_analytics_data(session)

	def override_database_session():
		with session_factory() as session:
			yield session

	app.dependency_overrides[get_database_session] = override_database_session
	try:
		with TestClient(app, headers=admin_headers(session_factory)) as client:
			response = client.get("/analytics/devices")
	finally:
		app.dependency_overrides.pop(get_database_session, None)

	assert response.status_code == 200
	assert response.json()["total_devices"] == 3
	assert response.json()["total_alerts"] == 3


def test_existing_device_and_alert_endpoints_use_sqlite(session_factory) -> None:
	repository = SQLiteDeviceRepository(session_factory)

	def override_database_session():
		with session_factory() as session:
			yield session

	app.dependency_overrides[get_database_session] = override_database_session
	app.dependency_overrides[get_device_repository] = lambda: repository
	try:
		with TestClient(app, headers=admin_headers(session_factory)) as client:
			created = client.post(
				"/devices",
				json={
					"device_id": "sqlite-router",
					"name": "SQLite router",
					"device_type": "router",
					"ip_address": "192.168.10.10",
				},
			)
			duplicate = client.post(
				"/devices",
				json={
					"device_id": "sqlite-router",
					"name": "SQLite router",
					"device_type": "router",
					"ip_address": "192.168.10.10",
				},
			)
			updated = client.patch(
				"/devices/sqlite-router/status",
				json={"status": "offline"},
			)
			alerts = client.get("/alerts")
			analytics = client.get("/analytics/devices")
	finally:
		app.dependency_overrides.pop(get_database_session, None)
		app.dependency_overrides.pop(get_device_repository, None)

	assert created.status_code == 201
	assert duplicate.status_code == 409
	assert updated.status_code == 200
	assert updated.json()["status"] == "offline"
	assert alerts.status_code == 200
	assert len(alerts.json()) == 1
	assert alerts.json()[0]["device_id"] == "sqlite-router"
	assert analytics.status_code == 200
	assert analytics.json()["offline_count"] == 1
	assert analytics.json()["total_alerts"] == 1