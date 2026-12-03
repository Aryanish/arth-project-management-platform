"""Refresh-token lifecycle: issue, rotate, revoke.

Design
- Refresh tokens are opaque random strings; only their SHA-256 hash is stored.
- Every login starts a *family* (the session). Its id is embedded in the access token as
  the `sid` claim, so logging out or revoking the family also kills that session's access
  tokens immediately.
- Each refresh *rotates*: the presented token is marked `rotated_at` and a new token in the
  same family is issued.
- Presenting an already-rotated token outside the grace window means a token was copied
  and used twice, so the whole family is revoked and the event is audited. Inside the
  grace window (default 10 s) it is treated as two tabs refreshing at once: it is allowed
  and does not revoke anything.
"""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.models import RefreshToken, User
from app.services.activity_recorder import OUTCOME_FAILURE, EventType, record

logger = logging.getLogger("app.auth")

PRUNE_AFTER = timedelta(days=1)


@dataclass(frozen=True)
class IssuedTokens:
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


def _issue(db: Session, user: User, family_id: uuid.UUID) -> IssuedTokens:
    now = datetime.now(UTC)
    refresh_lifetime = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    raw_refresh = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=now + refresh_lifetime,
        )
    )
    access_token, _ = create_access_token(str(user.id), session_id=str(family_id))
    return IssuedTokens(
        access_token=access_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        refresh_token=raw_refresh,
        refresh_expires_in=int(refresh_lifetime.total_seconds()),
    )


def start_session(db: Session, user: User) -> IssuedTokens:
    """Begin a new session (login). The caller commits."""
    return _issue(db, user, uuid.uuid4())


def revoke_family(db: Session, family_id: uuid.UUID) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def is_session_active(db: Session, session_id: str) -> bool:
    """False once every token of the session has been revoked (logout or reuse detection)."""
    try:
        family_id = uuid.UUID(session_id)
    except ValueError:
        return False
    return (
        db.scalar(
            select(RefreshToken.id)
            .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
            .limit(1)
        )
        is not None
    )


def _reject(db: Session, message: str, reason: str, user_id: uuid.UUID | None = None) -> None:
    record(
        db,
        EventType.AUTH_REFRESH_REJECTED,
        actor_id=user_id,
        details={"reason": reason},
        outcome=OUTCOME_FAILURE,
    )
    db.commit()
    raise AuthenticationError(message)


def refresh_session(db: Session, raw_token: str) -> tuple[IssuedTokens, User]:
    now = datetime.now(UTC)
    row = db.scalar(
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(raw_token))
        .with_for_update()
    )
    if row is None:
        _reject(db, "Refresh token is invalid", "unknown_token")
    assert row is not None

    if row.revoked_at is not None:
        _reject(db, "Refresh token has been revoked", "revoked", row.user_id)
    if row.expires_at <= now:
        _reject(db, "Refresh token has expired", "expired", row.user_id)

    if row.rotated_at is not None:
        age = (now - row.rotated_at).total_seconds()
        if age > settings.REFRESH_TOKEN_REUSE_GRACE_SECONDS:
            revoke_family(db, row.family_id)
            record(
                db,
                EventType.AUTH_REFRESH_REUSE_DETECTED,
                actor_id=row.user_id,
                details={"family_id": str(row.family_id), "seconds_since_rotation": int(age)},
                outcome=OUTCOME_FAILURE,
            )
            db.commit()
            logger.warning(
                "Refresh token reuse detected for user %s; session %s revoked",
                row.user_id,
                row.family_id,
            )
            raise AuthenticationError("Refresh token was already used; please log in again")
    else:
        row.rotated_at = now

    user = db.get(User, row.user_id)
    if user is None:
        _reject(db, "User for this token no longer exists", "user_missing")
    assert user is not None

    tokens = _issue(db, user, row.family_id)
    db.execute(delete(RefreshToken).where(RefreshToken.expires_at < now - PRUNE_AFTER))
    record(db, EventType.AUTH_TOKEN_REFRESHED, actor_id=user.id)
    db.commit()
    return tokens, user
