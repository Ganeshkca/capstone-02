from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class DeviceRecord(Base):
	__tablename__ = "devices"

	id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
	device_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
	name: Mapped[str] = mapped_column(String(255), nullable=False)
	device_type: Mapped[str] = mapped_column(String(32), nullable=False)
	ip_address: Mapped[str] = mapped_column(String(45), nullable=False)
	status: Mapped[str] = mapped_column(String(16), nullable=False)
	alerts: Mapped[list["AlertRecord"]] = relationship(back_populates="device")


class AlertRecord(Base):
	__tablename__ = "alerts"

	id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
	device_id: Mapped[str] = mapped_column(
		String(100),
		ForeignKey("devices.device_id", ondelete="CASCADE"),
		nullable=False,
	)
	message: Mapped[str] = mapped_column(String(512), nullable=False)
	timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
	device: Mapped[DeviceRecord] = relationship(back_populates="alerts")


Index(
	"ix_alerts_device_timestamp_id",
	AlertRecord.device_id,
	AlertRecord.timestamp.desc(),
	AlertRecord.id.desc(),
)