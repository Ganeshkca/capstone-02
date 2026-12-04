import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_database_session
from app.db.models import UserRow
from app.dependencies import get_device_repository
from app.main import app
from app.repositories.sqlite_device_repository import SQLiteDeviceRepository
from app.security import hash_password, verify_password
from scripts import seed_users as seed_command
from scripts.seed_users import load_demo_passwords, seed_users


@pytest.fixture
def session():
	engine = create_engine(
		"sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
	)
	Base.metadata.create_all(engine)
	with Session(engine, expire_on_commit=False) as test_session:
		yield test_session
	engine.dispose()


@pytest.fixture
def demo_passwords():
	return {"admin": secrets.token_urlsafe(24), "viewer": secrets.token_urlsafe(24)}


def test_seed_is_idempotent_and_preserves_existing_users(session, demo_passwords) -> None:
	existing_hash = hash_password(secrets.token_urlsafe(24))
	session.add(UserRow(username="other", hashed_password=existing_hash, role="viewer", is_active=False))
	session.commit()
	created, skipped = seed_users(session, demo_passwords)
	assert created == ["admin", "viewer"]
	assert skipped == []
	users = {user.username: user for user in session.scalars(select(UserRow)).all()}
	assert set(users) == {"admin", "viewer", "other"}
	for username in ("admin", "viewer"):
		assert users[username].role == username
		assert users[username].is_active is True
		assert verify_password(demo_passwords[username], users[username].hashed_password)
	original_hashes = {username: user.hashed_password for username, user in users.items()}
	new_passwords = {"admin": secrets.token_urlsafe(24), "viewer": secrets.token_urlsafe(24)}
	created, skipped = seed_users(session, new_passwords)
	assert created == []
	assert skipped == ["admin", "viewer"]
	session.expire_all()
	users = {user.username: user for user in session.scalars(select(UserRow)).all()}
	assert all(users[username].hashed_password == original_hashes[username] for username in users)
	assert users["other"].is_active is False
	assert all(verify_password(demo_passwords[username], users[username].hashed_password) for username in ("admin", "viewer"))


def test_existing_demo_user_is_not_overwritten(session, demo_passwords) -> None:
	existing_hash = hash_password(secrets.token_urlsafe(24))
	session.add(UserRow(username="admin", hashed_password=existing_hash, role="viewer", is_active=False))
	session.commit()
	created, skipped = seed_users(session, demo_passwords)
	assert created == ["viewer"]
	assert skipped == ["admin"]
	admin = session.scalar(select(UserRow).where(UserRow.username == "admin"))
	assert admin is not None
	assert admin.role == "viewer"
	assert admin.is_active is False
	assert admin.hashed_password == existing_hash


@pytest.mark.parametrize("invalid", ["", " " * 12, "too-short", "replace-with-a-private-admin-password", "x" * 129])
def test_invalid_password_does_not_create_any_user(session, demo_passwords, invalid) -> None:
	demo_passwords["admin"] = invalid
	with pytest.raises(ValueError, match="DEMO_ADMIN_PASSWORD"):
		seed_users(session, demo_passwords)
	assert session.scalars(select(UserRow)).all() == []


def test_passwords_are_read_from_local_env_file(tmp_path, demo_passwords) -> None:
	path = tmp_path / ".env"
	path.write_text(
		f"DEMO_ADMIN_PASSWORD={demo_passwords['admin']}\nDEMO_VIEWER_PASSWORD={demo_passwords['viewer']}\n",
		encoding="utf-8",
	)
	assert load_demo_passwords(path) == demo_passwords


def test_missing_or_placeholder_env_is_rejected(tmp_path) -> None:
	path = tmp_path / ".env"
	with pytest.raises(ValueError, match="local .env"):
		load_demo_passwords(path)
	path.write_text("DEMO_ADMIN_PASSWORD=replace-with-a-private-admin-password\n", encoding="utf-8")
	with pytest.raises(ValueError, match="DEMO_ADMIN_PASSWORD"):
		load_demo_passwords(path)


def test_seeded_accounts_use_existing_auth_and_role_controls(session, demo_passwords) -> None:
	seed_users(session, demo_passwords)
	factory = sessionmaker(bind=session.get_bind(), autoflush=False, expire_on_commit=False)

	def override_database_session():
		with factory() as test_session:
			yield test_session

	app.dependency_overrides[get_database_session] = override_database_session
	app.dependency_overrides[get_device_repository] = lambda: SQLiteDeviceRepository(factory)
	try:
		with TestClient(app) as client:
			headers = {}
			for username in ("admin", "viewer"):
				login = client.post("/auth/login", json={"username": username, "password": demo_passwords[username]})
				assert login.status_code == 200
				headers[username] = {"Authorization": f"Bearer {login.json()['access_token']}"}
				profile = client.get("/auth/me", headers=headers[username])
				assert profile.status_code == 200
				assert profile.json()["username"] == username
				assert profile.json()["role"] == username
				assert "password" not in profile.json()
				assert "hashed_password" not in profile.json()

			assert client.get("/auth/me").status_code == 401
			assert client.get("/auth/me", headers={"Authorization": "Bearer invalid"}).status_code == 401
			payload = {"device_id": "seed-test-router", "name": "Seed test router", "device_type": "router", "ip_address": "192.0.2.10"}
			assert client.post("/devices", json=payload, headers=headers["viewer"]).status_code == 403
			assert client.post("/devices", json=payload, headers=headers["admin"]).status_code == 201
			assert client.patch("/devices/seed-test-router/status", json={"status": "offline"}, headers=headers["viewer"]).status_code == 403
			assert client.patch("/devices/seed-test-router/status", json={"status": "offline"}, headers=headers["admin"]).status_code == 200
	finally:
		app.dependency_overrides.pop(get_database_session, None)
		app.dependency_overrides.pop(get_device_repository, None)


def test_seed_command_does_not_print_passwords_or_hashes(session, demo_passwords, monkeypatch, capsys) -> None:
	factory = sessionmaker(bind=session.get_bind(), expire_on_commit=False)
	monkeypatch.setattr(seed_command, "SessionLocal", factory)
	monkeypatch.setattr(seed_command, "load_demo_passwords", lambda: demo_passwords)
	seed_command.main()
	seed_command.main()
	output = capsys.readouterr()
	assert "Created: admin, viewer" in output.out
	assert "Skipped existing: admin, viewer" in output.out
	assert not any(password in output.out or password in output.err for password in demo_passwords.values())
	stored_hashes = session.scalars(select(UserRow.hashed_password)).all()
	assert not any(hashed in output.out or hashed in output.err for hashed in stored_hashes)


def test_seed_command_rolls_back_and_redacts_errors(session, demo_passwords, monkeypatch, capsys) -> None:
	factory = sessionmaker(bind=session.get_bind(), expire_on_commit=False)
	monkeypatch.setattr(seed_command, "SessionLocal", factory)
	monkeypatch.setattr(seed_command, "load_demo_passwords", lambda: demo_passwords)
	first_hash = hash_password(demo_passwords["admin"])
	calls = []

	def fail_second_hash(password):
		calls.append(True)
		if len(calls) == 1:
			return first_hash
		raise RuntimeError(password)

	monkeypatch.setattr(seed_command, "hash_password", fail_second_hash)
	with pytest.raises(SystemExit) as result:
		seed_command.main()
	output = capsys.readouterr()
	assert str(result.value) == "Unable to seed demo users; the transaction was not completed."
	assert not any(password in str(result.value) or password in output.out or password in output.err for password in demo_passwords.values())
	assert session.scalars(select(UserRow)).all() == []