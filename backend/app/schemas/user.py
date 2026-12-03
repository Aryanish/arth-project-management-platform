import uuid
from datetime import datetime

from pydantic import EmailStr

from app.schemas.common import ORMModel


class UserSummary(ORMModel):
    id: uuid.UUID
    name: str
    email: EmailStr


class UserRead(UserSummary):
    created_at: datetime
    updated_at: datetime
