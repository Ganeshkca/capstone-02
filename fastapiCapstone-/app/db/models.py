from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import TypeDecorator

from app.database import Base


class UTCDateTime(TypeDecorator[datetime]):
	impl = DateTime(timezone=True)
	cache_ok = True

	def process_bind_param(
		self, value: datetime | None, dialect: Dialect
	) -> datetime | None:
		if value is None:
			return None
		if value.tzinfo is None or value.utcoffset() is None:
			raise ValueError("created_at must have a timezone")
		return value.astimezone(timezone.utc).replace(tzinfo=None)

	def process_result_value(
		self, value: datetime | None, dialect: Dialect
	) -> datetime | None:
		if value is None:
			return None
		if value.tzinfo is None:
			return value.replace(tzinfo=timezone.utc)
		return value.astimezone(timezone.utc)


class UserRow(Base):
	__tablename__ = "users"
	__table_args__ = (CheckConstraint("role IN ('admin', 'viewer')", name="ck_users_role"),)

	id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
	username: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
	hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
	role: Mapped[str] = mapped_column(String(16), nullable=False)
	is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
	created_at: Mapped[datetime] = mapped_column(
		UTCDateTime(), nullable=False, default=lambda: datetime.now(timezone.utc)
	)