from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base, initialize_database
from app.db.models import UserRow
from app.schemas import LoginRequest, TokenResponse, UserResponse


@pytest.fixture
def session():
	engine = create_engine("sqlite://")
	Base.metadata.create_all(engine)
	with Session(engine) as test_session:
		yield test_session
	engine.dispose()


def test_initialize_database_registers_user_table(monkeypatch) -> None:
	engine = create_engine("sqlite://")
	monkeypatch.setattr("app.database.engine", engine)
	initialize_database()
	initialize_database()
	assert "users" in inspect(engine).get_table_names()
	indexes = inspect(engine).get_indexes("users")
	assert any(index["column_names"] == ["username"] and index["unique"] for index in indexes)
	engine.dispose()


def test_username_is_unique_and_indexed(session) -> None:
	session.add(UserRow(username="operator", hashed_password="hash-one", role="admin"))
	session.commit()
	session.add(UserRow(username="operator", hashed_password="hash-two", role="viewer"))
	with pytest.raises(IntegrityError):
		session.commit()
	session.rollback()
	assert len(session.scalars(select(UserRow)).all()) == 1


@pytest.mark.parametrize("role", ["admin", "viewer"])
def test_allowed_roles_and_utc_created_at(session, role) -> None:
	user = UserRow(username=role, hashed_password="hash", role=role)
	session.add(user)
	session.commit()
	session.expire_all()
	stored = session.scalar(select(UserRow).where(UserRow.username == role))
	assert stored is not None
	assert stored.is_active is True
	assert stored.created_at.utcoffset() == timedelta(0)
	assert stored.created_at <= datetime.now(timezone.utc)


def test_database_rejects_other_roles(session) -> None:
	session.add(UserRow(username="operator", hashed_password="hash", role="owner"))
	with pytest.raises(IntegrityError):
		session.commit()
	session.rollback()


def test_created_at_normalizes_non_utc_timestamp(session) -> None:
	created_at = datetime(2026, 12, 4, 12, tzinfo=timezone(timedelta(hours=2)))
	session.add(
		UserRow(username="operator", hashed_password="hash", role="viewer", created_at=created_at)
	)
	session.commit()
	session.expire_all()
	stored = session.scalar(select(UserRow).where(UserRow.username == "operator"))
	assert stored is not None
	assert stored.created_at == datetime(2026, 12, 4, 10, tzinfo=timezone.utc)
	assert stored.created_at.utcoffset() == timedelta(0)


def test_user_response_excludes_password_hash(session) -> None:
	user = UserRow(username="operator", hashed_password="private-hash", role="viewer")
	session.add(user)
	session.commit()
	response = UserResponse.model_validate(user)
	assert response.username == "operator"
	assert "hashed_password" not in response.model_dump()
	assert "private-hash" not in response.model_dump_json()
	assert "hashed_password" not in UserResponse.model_json_schema()["properties"]


def test_login_and_token_schemas_do_not_expose_hashes() -> None:
	login = LoginRequest(username="operator", password="private-password")
	token = TokenResponse(access_token="example-token", hashed_password="private-hash")
	assert "private-password" not in repr(login)
	assert "private-password" not in login.model_dump_json()
	assert token.model_dump() == {"access_token": "example-token", "token_type": "bearer"}
	assert "hashed_password" not in TokenResponse.model_json_schema()["properties"]
	with pytest.raises(ValidationError):
		LoginRequest(username=" ", password="private-password")