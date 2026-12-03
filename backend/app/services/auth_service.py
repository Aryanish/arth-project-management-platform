import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import TokenPayload, hash_password, verify_password
from app.models import RevokedToken, User
from app.schemas.auth import LoginRequest, RegisterRequest
from app.services import token_service
from app.services.activity_recorder import OUTCOME_FAILURE, EventType, record
from app.services.token_service import IssuedTokens

logger = logging.getLogger("app.auth")


def register_user(db: Session, data: RegisterRequest) -> User:
    if db.scalar(select(User.id).where(User.email == data.email)):
        raise ConflictError("An account with this email already exists")
    user = User(name=data.name, email=data.email, password_hash=hash_password(data.password))
    db.add(user)
    db.flush()
    record(db, EventType.AUTH_REGISTERED, actor_id=user.id, target_type="user", target_id=user.id)
    db.commit()
    db.refresh(user)
    logger.info("Registered user %s", user.id)
    return user


def login_user(db: Session, data: LoginRequest) -> tuple[IssuedTokens, User]:
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None or not verify_password(data.password, user.password_hash):
        record(
            db,
            EventType.AUTH_LOGIN_FAILED,
            actor_id=user.id if user else None,
            details={"email": data.email},
            outcome=OUTCOME_FAILURE,
        )
        db.commit()
        raise AuthenticationError("Invalid email or password")
    tokens = token_service.start_session(db, user)
    record(db, EventType.AUTH_LOGIN, actor_id=user.id)
    db.commit()
    logger.info("User %s logged in", user.id)
    return tokens, user


def logout_user(db: Session, user: User, payload: TokenPayload) -> None:
    """Revoke the access token and, via its `sid` claim, the whole refresh-token family."""
    if db.get(RevokedToken, payload.jti) is None:
        db.add(RevokedToken(jti=payload.jti, expires_at=payload.expires_at))
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < datetime.now(UTC)))
    if payload.session_id:
        token_service.revoke_family(db, uuid.UUID(payload.session_id))
    record(db, EventType.AUTH_LOGOUT, actor_id=user.id)
    db.commit()


def refresh_tokens(db: Session, refresh_token: str) -> tuple[IssuedTokens, User]:
    return token_service.refresh_session(db, refresh_token)


def is_token_revoked(db: Session, jti: str) -> bool:
    return db.get(RevokedToken, jti) is not None
