import uuid
from dataclasses import dataclass

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError
from app.core.security import TokenPayload, decode_access_token
from app.database.connection import get_db
from app.models import User
from app.services.auth_service import is_token_revoked
from app.services.token_service import is_session_active

bearer_scheme = HTTPBearer(
    auto_error=False, description="Paste the access token from /api/auth/login"
)


@dataclass
class AuthContext:
    user: User
    token: TokenPayload


def get_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Authentication token is missing")
    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Authentication token has expired") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Authentication token is invalid") from exc

    if is_token_revoked(db, payload.jti):
        raise AuthenticationError("Authentication token has been revoked")
    if payload.session_id and not is_session_active(db, payload.session_id):
        raise AuthenticationError("Authentication session has been revoked")

    try:
        user_id = uuid.UUID(payload.subject)
    except ValueError as exc:
        raise AuthenticationError("Authentication token is invalid") from exc

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("User for this token no longer exists")
    return AuthContext(user=user, token=payload)


def get_current_user(auth: AuthContext = Depends(get_auth_context)) -> User:
    return auth.user
