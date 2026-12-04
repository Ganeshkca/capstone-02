import os
from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


DATABASE_PATH = Path(__file__).resolve().parents[1] / "netpulse.db"
DATABASE_URL = os.getenv("NETPULSE_DATABASE_URL", f"sqlite:///{DATABASE_PATH}")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)


if engine.dialect.name == "sqlite":
	@event.listens_for(engine, "connect")
	def enable_sqlite_foreign_keys(connection, _record) -> None:
		cursor = connection.cursor()
		cursor.execute("PRAGMA foreign_keys=ON")
		cursor.close()


class Base(DeclarativeBase):
	pass


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def initialize_database() -> None:
	from app import db_models
	from app.db import models

	Base.metadata.create_all(bind=engine)
	for table in Base.metadata.tables.values():
		for index in table.indexes:
			index.create(bind=engine, checkfirst=True)


def get_database_session() -> Generator[Session, None, None]:
	session = SessionLocal()
	try:
		yield session
	finally:
		session.close()