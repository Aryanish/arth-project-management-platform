from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.common import ApiResponse, ok
from app.schemas.dashboard import DashboardStats
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "/stats",
    response_model=ApiResponse[DashboardStats],
    summary="Statistics computed only over projects the user is a member of",
)
def stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return ok(dashboard_service.get_stats(db, current_user))
