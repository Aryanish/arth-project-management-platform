import uuid
from datetime import datetime
from typing import Any

from app.schemas.common import ORMModel
from app.schemas.user import UserSummary


class TimelineEvent(ORMModel):
    """An event as shown to project members."""

    id: uuid.UUID
    event_type: str
    created_at: datetime
    actor: UserSummary | None
    target_type: str | None
    target_id: uuid.UUID | None
    message: str
    details: dict[str, Any]


class AuditEvent(TimelineEvent):
    """An audit-log entry; adds the security metadata members do not see."""

    category: str
    outcome: str
    project_id: uuid.UUID | None
    request_id: str | None
    ip_address: str | None
