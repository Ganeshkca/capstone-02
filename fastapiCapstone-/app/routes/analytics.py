from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_database_session
from app.models import DeviceAnalyticsResponse
from app.repositories.analytics_repository import get_device_analytics


router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/devices", response_model=DeviceAnalyticsResponse)
def read_device_analytics(
	session: Session = Depends(get_database_session),
) -> DeviceAnalyticsResponse:
	return get_device_analytics(session)