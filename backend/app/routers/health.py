from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.common import ok

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service and database health check")
def health(db: Session = Depends(get_db)) -> dict:
    db.execute(text("SELECT 1"))
    return ok({"status": "healthy", "database": "connected"})
