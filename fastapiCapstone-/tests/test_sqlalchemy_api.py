import asyncio
import json

import pytest
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import database
from app.dependencies import get_device_repository, get_device_service
from app.main import app
from app.repositories.contracts import DeviceRepository
from app.services.device_service import DeviceService


@pytest.fixture
def database_engine(monkeypatch, tmp_path):
	engine = create_engine(
		f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False}
	)
	database.Base.metadata.create_all(bind=engine)
	monkeypatch.setattr(database, "SessionLocal", sessionmaker(bind=engine))
	yield engine
	engine.dispose()


def request(application, method, path, body=None):
	async def run():
		messages = []
		payload = json.dumps(body).encode() if body is not None else b""

		async def receive():
			return {"type": "http.request", "body": payload, "more_body": False}

		async def send(message):
			messages.append(message)

		await application(
			{
				"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
				"method": method, "scheme": "http", "path": path,
				"raw_path": path.encode(), "query_string": b"",
				"headers": [(b"content-type", b"application/json")],
				"client": ("testclient", 1234), "server": ("testserver", 80),
			},
			receive,
			send,
		)
		status = next(message["status"] for message in messages if message["type"] == "http.response.start")
		content = b"".join(message.get("body", b"") for message in messages if message["type"] == "http.response.body")
		return status, json.loads(content)

	return asyncio.run(run())


def test_http_device_workflow_persists_and_preserves_contract(database_engine) -> None:
	device = {
		"device_id": "router-01", "name": "Main router", "device_type": "router",
		"ip_address": "192.168.1.10", "status": "online",
	}
	status, created = request(app, "POST", "/devices", device)
	assert status == 201
	assert created == device
	assert request(app, "GET", "/devices/router-01") == (200, device)
	assert request(app, "POST", "/devices", device)[0] == 409
	assert request(app, "GET", "/devices/missing")[0] == 404
	assert request(app, "PATCH", "/devices/missing/status", {"status": "offline"})[0] == 404
	assert request(app, "POST", "/devices", {**device, "ip_address": "invalid"})[0] == 422
	assert request(app, "PATCH", "/devices/router-01/status", {"status": "invalid"})[0] == 422
	assert request(app, "GET", "/devices/summary") == (200, {
		"total_devices": 1, "online_count": 1, "offline_count": 0, "device_types": ["router"],
	})
	assert request(app, "GET", "/devices/router-01/probe") == (200, {
		"device_id": "router-01", "reachable": True, "simulated": True,
	})
	assert request(app, "GET", "/devices/missing/probe")[0] == 404
	assert request(app, "PATCH", "/devices/router-01/status", {"status": "offline"})[0] == 200
	assert request(app, "PATCH", "/devices/router-01/status", {"status": "offline"})[0] == 200
	status, alerts = request(app, "GET", "/alerts")
	assert status == 200
	assert len(alerts) == 1
	assert alerts[0]["device_id"] == "router-01"
	assert alerts[0]["message"] == "Device router-01 went offline."
	assert alerts[0]["timestamp"].endswith("Z")
	assert request(app, "GET", "/devices")[1][0]["status"] == "offline"
	assert request(app, "GET", "/health") == (200, {"status": "ok"})


def test_initial_offline_device_does_not_create_alert(database_engine) -> None:
	device = {
		"device_id": "switch-01", "name": "Switch", "device_type": "switch",
		"ip_address": "192.168.1.11", "status": "offline",
	}
	assert request(app, "POST", "/devices", device)[0] == 201
	assert request(app, "GET", "/alerts") == (200, [])


def test_request_shares_session_and_repository(database_engine) -> None:
	test_app = FastAPI(dependencies=[Depends(database.get_session, scope="function")])

	@test_app.get("/")
	def check(
		repository: DeviceRepository = Depends(get_device_repository),
		service: DeviceService = Depends(get_device_service),
		session=Depends(database.get_session, scope="function"),
	):
		return {"same_repository": service._repository is repository, "same_session": repository._session is session}

	assert request(test_app, "GET", "/") == (200, {"same_repository": True, "same_session": True})