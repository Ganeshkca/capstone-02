import logging
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.database import Base, get_database_session
from app.db.models import UserRow
from app.db_models import DeviceRecord
from app.dependencies import get_device_repository
from app.main import app
from app.repositories.sqlite_device_repository import SQLiteDeviceRepository
from app.security import DUMMY_PASSWORD_HASH, hash_password


@pytest.fixture(scope="module")
def password_hash() -> str:
	return hash_password("test-password")


@pytest.fixture
def session_factory(password_hash):
	engine = create_engine(
		"sqlite://",
		connect_args={"check_same_thread": False},
		poolclass=StaticPool,
	)
	Base.metadata.create_all(engine)
	factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
	with factory() as session:
		session.add_all(
			[
				UserRow(username="admin", hashed_password=password_hash, role="admin"),
				UserRow(username="viewer", hashed_password=password_hash, role="viewer"),
				UserRow(username="inactive", hashed_password=password_hash, role="viewer", is_active=False),
				UserRow(username="malformed", hashed_password="$argon2id$broken", role="viewer"),
				DeviceRecord(device_id="router-01", name="Router", device_type="router", ip_address="192.0.2.1", status="online"),
			]
		)
		session.commit()
	yield factory
	engine.dispose()


@pytest.fixture
def client(session_factory):
	def override_database_session():
		with session_factory() as session:
			yield session

	app.dependency_overrides[get_database_session] = override_database_session
	app.dependency_overrides[get_device_repository] = lambda: SQLiteDeviceRepository(session_factory)
	try:
		with TestClient(app) as test_client:
			yield test_client
	finally:
		app.dependency_overrides.pop(get_database_session, None)
		app.dependency_overrides.pop(get_device_repository, None)


def login_headers(client, username: str) -> dict[str, str]:
	response = client.post("/auth/login", json={"username": username, "password": "test-password"})
	assert response.status_code == 200
	return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_public_routes_remain_accessible(client) -> None:
	assert client.get("/health").status_code == 200
	assert client.get("/docs").status_code == 200
	assert client.get("/openapi.json").status_code == 200


@pytest.mark.parametrize("username", ["admin", "viewer"])
def test_valid_login_and_safe_profile(client, username) -> None:
	headers = login_headers(client, username)
	response = client.get("/auth/me", headers=headers)
	assert response.status_code == 200
	assert response.json()["username"] == username
	assert response.json()["role"] == username
	assert "hashed_password" not in response.json()
	assert "password" not in response.json()


@pytest.mark.parametrize("username,password", [
	("admin", "wrong-password"),
	("missing", "wrong-password"),
	("' OR 1=1 --", "test-password"),
	("inactive", "test-password"),
	("malformed", "test-password"),
])
def test_invalid_login_is_generic(client, username, password) -> None:
	response = client.post("/auth/login", json={"username": username, "password": password})
	assert response.status_code == 401
	assert response.json() == {"detail": "Invalid credentials"}
	assert response.headers["www-authenticate"] == "Bearer"


def test_unknown_user_verifies_dummy_hash(client, monkeypatch) -> None:
	from app.routes import auth as auth_routes

	verified_hashes = []
	original_verify = auth_routes.verify_password

	def spy_verify(password, hashed_password):
		verified_hashes.append(hashed_password)
		return original_verify(password, hashed_password)

	monkeypatch.setattr(auth_routes, "verify_password", spy_verify)
	response = client.post("/auth/login", json={"username": "missing", "password": "test-password"})
	assert response.status_code == 401
	assert verified_hashes == [DUMMY_PASSWORD_HASH]


@pytest.mark.parametrize("path", [
	"/auth/me", "/devices", "/devices/summary", "/devices/router-01",
	"/devices/router-01/probe", "/alerts", "/analytics/devices",
])
def test_missing_token_is_rejected_for_protected_reads(client, path) -> None:
	response = client.get(path)
	assert response.status_code == 401
	assert response.json() == {"detail": "Invalid credentials"}
	assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("method,path,body", [
	("POST", "/devices", {"device_id": "new", "name": "New", "device_type": "router", "ip_address": "192.0.2.2"}),
	("PATCH", "/devices/router-01/status", {"status": "offline"}),
])
def test_missing_token_is_rejected_for_writes(client, method, path, body) -> None:
	response = client.request(method, path, json=body)
	assert response.status_code == 401
	assert response.headers["www-authenticate"] == "Bearer"


def test_invalid_expired_and_tampered_tokens_are_rejected(client) -> None:
	now = datetime.now(timezone.utc)
	claims = {"sub": "1", "iat": now - timedelta(minutes=2), "exp": now - timedelta(minutes=1), "ver": "a" * 64}
	expired = jwt.encode(claims, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
	claims["exp"] = now + timedelta(minutes=30)
	tampered = jwt.encode(claims, "different-test-signing-key-with-at-least-32-characters", algorithm=JWT_ALGORITHM)
	for token in ("invalid-token", expired, tampered):
		response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
		assert response.status_code == 401
		assert response.json() == {"detail": "Invalid credentials"}
		assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("subject", ["0", "-1", "abc", "9" * 100])
def test_invalid_token_subject_is_rejected(client, subject) -> None:
	now = datetime.now(timezone.utc)
	token = jwt.encode(
		{"sub": subject, "iat": now, "exp": now + timedelta(minutes=30), "ver": "a" * 64},
		JWT_SECRET_KEY,
		algorithm=JWT_ALGORITHM,
	)
	response = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
	assert response.status_code == 401
	assert response.headers["www-authenticate"] == "Bearer"


def test_inactive_and_deleted_users_cannot_use_existing_tokens(client, session_factory) -> None:
	viewer_headers = login_headers(client, "viewer")
	with session_factory() as session:
		viewer = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
		viewer.is_active = False
		session.commit()
	assert client.get("/auth/me", headers=viewer_headers).status_code == 401
	with session_factory() as session:
		viewer = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
		session.delete(viewer)
		session.commit()
	assert client.get("/auth/me", headers=viewer_headers).status_code == 401


def test_deleted_user_token_cannot_authenticate_reused_id(client, session_factory, password_hash) -> None:
	with session_factory() as session:
		original = UserRow(username="original", hashed_password=password_hash, role="viewer")
		session.add(original)
		session.commit()
		original_id = original.id
	headers = login_headers(client, "original")
	with session_factory() as session:
		original = session.get(UserRow, original_id)
		session.delete(original)
		session.commit()
		replacement = UserRow(username="replacement", hashed_password=password_hash, role="admin")
		session.add(replacement)
		session.commit()
		assert replacement.id == original_id
	assert client.get("/auth/me", headers=headers).status_code == 401


def test_password_change_invalidates_existing_token(client, session_factory) -> None:
	headers = login_headers(client, "viewer")
	with session_factory() as session:
		viewer = session.scalar(select(UserRow).where(UserRow.username == "viewer"))
		viewer.hashed_password = hash_password("new-test-password")
		session.commit()
	assert client.get("/auth/me", headers=headers).status_code == 401


def test_viewer_reads_and_admin_writes(client) -> None:
	viewer_headers = login_headers(client, "viewer")
	for path in ("/devices", "/devices/summary", "/devices/router-01", "/devices/router-01/probe", "/alerts", "/analytics/devices"):
		assert client.get(path, headers=viewer_headers).status_code == 200
	payload = {"device_id": "new", "name": "New", "device_type": "router", "ip_address": "192.0.2.2"}
	assert client.post("/devices", json=payload, headers=viewer_headers).status_code == 403
	assert client.patch("/devices/router-01/status", json={"status": "offline"}, headers=viewer_headers).status_code == 403
	admin_headers = login_headers(client, "admin")
	assert client.post("/devices", json=payload, headers=admin_headers).status_code == 201
	assert client.patch("/devices/router-01/status", json={"status": "offline"}, headers=admin_headers).status_code == 200


def test_authorization_uses_current_database_role(client, session_factory) -> None:
	headers = login_headers(client, "admin")
	with session_factory() as session:
		admin = session.scalar(select(UserRow).where(UserRow.username == "admin"))
		admin.role = "viewer"
		session.commit()
	response = client.patch("/devices/router-01/status", json={"status": "offline"}, headers=headers)
	assert response.status_code == 403


@pytest.mark.parametrize("device_id", ["", "   ", "x" * 101])
def test_device_id_is_validated_on_server(client, device_id) -> None:
	headers = login_headers(client, "admin")
	response = client.post(
		"/devices", headers=headers,
		json={"device_id": device_id, "name": "New", "device_type": "router", "ip_address": "192.0.2.2"},
	)
	assert response.status_code == 422


def test_login_redacts_passwords_and_hashes_from_errors_and_logs(client, caplog) -> None:
	caplog.set_level(logging.INFO)
	password = "sensitive-test-password"
	response = client.post("/auth/login", json={"username": "admin", "password": password})
	assert response.status_code == 401
	assert password not in response.text
	assert password not in caplog.text
	response = client.post("/auth/login", json={"username": " ", "password": password})
	assert response.status_code == 422
	assert password not in response.text
	assert password not in caplog.text
	assert "argon2" not in response.text
	assert "argon2" not in caplog.text
	headers = login_headers(client, "admin")
	response = client.post("/devices", headers=headers, json={"device_id": "", "password": password})
	assert response.status_code == 422
	assert password not in response.text
	assert password not in caplog.text


def test_security_headers_and_restricted_cors(client) -> None:
	response = client.get("/health")
	assert response.headers["x-content-type-options"] == "nosniff"
	assert response.headers["x-frame-options"] == "DENY"
	assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
	preflight_headers = {
		"Origin": "http://127.0.0.1:5173",
		"Access-Control-Request-Method": "POST",
		"Access-Control-Request-Headers": "authorization,content-type",
	}
	allowed = client.options("/devices", headers=preflight_headers)
	assert allowed.status_code == 200
	assert allowed.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
	assert allowed.headers["x-content-type-options"] == "nosniff"
	denied = client.options("/devices", headers={**preflight_headers, "Origin": "https://untrusted.invalid"})
	assert denied.status_code == 400
	assert "access-control-allow-origin" not in denied.headers
	denied_method = client.options("/devices", headers={**preflight_headers, "Access-Control-Request-Method": "DELETE"})
	assert denied_method.status_code == 400
	denied_header = client.options("/devices", headers={**preflight_headers, "Access-Control-Request-Headers": "x-unapproved"})
	assert denied_header.status_code == 400


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173"])
def test_both_local_frontend_origins_are_allowed(client, origin) -> None:
	response = client.options(
		"/auth/login",
		headers={
			"Origin": origin,
			"Access-Control-Request-Method": "POST",
			"Access-Control-Request-Headers": "authorization,content-type",
		},
	)
	assert response.status_code == 200
	assert response.headers["access-control-allow-origin"] == origin


def test_unexpected_error_is_generic_and_keeps_security_headers(client, caplog) -> None:
	caplog.set_level(logging.ERROR)
	secret = "sensitive-exception-value"
	original = app.dependency_overrides[get_database_session]

	def fail_database_session():
		raise RuntimeError(secret)

	app.dependency_overrides[get_database_session] = fail_database_session
	try:
		response = client.post(
			"/auth/login",
			json={"username": "admin", "password": "test-password"},
			headers={"Origin": "http://127.0.0.1:5173"},
		)
	finally:
		app.dependency_overrides[get_database_session] = original
	assert response.status_code == 500
	assert response.json() == {"detail": "Internal server error"}
	assert response.headers["x-content-type-options"] == "nosniff"
	assert response.headers["x-frame-options"] == "DENY"
	assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
	assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
	assert secret not in response.text
	assert secret not in caplog.text