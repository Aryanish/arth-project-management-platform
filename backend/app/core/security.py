import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.core.config import settings

_password_hash = PasswordHash((Argon2Hasher(),))


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:
        return False


@dataclass(frozen=True)
class TokenPayload:
    subject: str
    jti: str
    issued_at: datetime
    expires_at: datetime
    session_id: str | None = None


def create_access_token(
    subject: str, expires_minutes: int | None = None, session_id: str | None = None
) -> tuple[str, TokenPayload]:
    """`session_id` ties the token to a refresh-token family (the `sid` claim)."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=expires_minutes or settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = TokenPayload(
        subject=subject,
        jti=uuid.uuid4().hex,
        issued_at=now,
        expires_at=expires_at,
        session_id=session_id,
    )
    claims = {
        "sub": payload.subject,
        "jti": payload.jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "type": "access",
    }
    if session_id is not None:
        claims["sid"] = session_id
    token = jwt.encode(claims, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, payload


def decode_access_token(token: str) -> TokenPayload:
    """Raises jwt.PyJWTError subclasses for invalid, tampered or expired tokens."""
    claims = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
        options={"require": ["sub", "exp", "iat", "jti"]},
    )
    if claims.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type")
    return TokenPayload(
        subject=claims["sub"],
        jti=claims["jti"],
        issued_at=datetime.fromtimestamp(claims["iat"], UTC),
        expires_at=datetime.fromtimestamp(claims["exp"], UTC),
        session_id=claims.get("sid"),
    )


def generate_refresh_token() -> str:
    """An opaque, unguessable token (384 bits). Only its hash is stored."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
