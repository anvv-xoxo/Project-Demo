from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.db.database import get_session
from app.models import DeviceAnalytics
from app.repositories.analytics_repository import SQLAlchemyAnalyticsRepository

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get(
    "/devices",
    response_model=DeviceAnalytics,
    dependencies=[Depends(get_current_user)],
)
def get_device_analytics(
    session: Session = Depends(get_session, scope="function"),
) -> DeviceAnalytics:
    return SQLAlchemyAnalyticsRepository(session).get_device_analytics()
