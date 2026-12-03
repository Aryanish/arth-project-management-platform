import threading
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.models.user import User

_clock_lock = threading.Lock()
_last_timestamp = datetime.min.replace(tzinfo=UTC)


def _utcnow() -> datetime:
    """Current UTC time, strictly increasing within a process.

    Two events recorded in the same microsecond would otherwise sort arbitrarily; the
    timeline's order must match the order things actually happened.
    """
    global _last_timestamp
    with _clock_lock:
        now = datetime.now(UTC)
        if now <= _last_timestamp:
            now = _last_timestamp + timedelta(microseconds=1)
        _last_timestamp = now
        return now


class ActivityEvent(Base):
    """One row per notable event; backs both the project timeline and the audit log.

    - `category = 'activity'` events are shown to project members in the timeline.
    - `category = 'audit'` events are security-relevant (sign-ins, token refreshes,
      PBAC denials, project deletion) and are only visible to the person they concern or,
      for events tied to a project, to that project's owner.

    Both FKs use `ON DELETE SET NULL`, so the history outlives the project or user it
    refers to. `target_id` deliberately has no FK for the same reason.
    `created_at` is set by the application (not `now()`), so events recorded in one
    transaction keep their real order.
    """

    __tablename__ = "activity_events"
    __table_args__ = (
        CheckConstraint("category IN ('activity', 'audit')", name="category_valid"),
        CheckConstraint("outcome IN ('success', 'denied', 'failure')", name="outcome_valid"),
        Index("ix_activity_events_project_id_created_at", "project_id", "created_at"),
        Index("ix_activity_events_actor_id_created_at", "actor_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False, default="success")

    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    target_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    target_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)

    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)

    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id])

    def __repr__(self) -> str:
        return f"<ActivityEvent {self.event_type} {self.id}>"
