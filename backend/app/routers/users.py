from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import get_current_user
from app.models import User
from app.schemas.common import ApiResponse, ok
from app.schemas.user import UserSummary

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/search",
    response_model=ApiResponse[list[UserSummary]],
    summary="Find registered users by email or name (used when adding project members)",
)
def search_users(
    q: str = Query(min_length=3, max_length=100, description="At least 3 characters"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pattern = f"%{q.strip()}%"
    users = db.scalars(
        select(User)
        .where(or_(User.email.ilike(pattern), User.name.ilike(pattern)))
        .order_by(User.name)
        .limit(10)
    ).all()
    return ok([UserSummary.model_validate(u) for u in users])
