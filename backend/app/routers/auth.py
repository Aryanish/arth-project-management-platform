from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.dependencies.auth import AuthContext, get_auth_context, get_current_user
from app.models import User
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.schemas.common import ApiResponse, ok
from app.schemas.user import UserRead
from app.services import auth_service
from app.services.token_service import IssuedTokens

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _token_response(tokens: IssuedTokens, user: User) -> TokenResponse:
    return TokenResponse(
        access_token=tokens.access_token,
        expires_in=tokens.expires_in,
        refresh_token=tokens.refresh_token,
        refresh_expires_in=tokens.refresh_expires_in,
        user=UserRead.model_validate(user),
    )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[UserRead],
    summary="Register a new user",
)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    user = auth_service.register_user(db, data)
    return ok(UserRead.model_validate(user), "Registration successful")


@router.post(
    "/login",
    response_model=ApiResponse[TokenResponse],
    summary="Log in and get an access token and a refresh token",
)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    tokens, user = auth_service.login_user(db, data)
    return ok(_token_response(tokens, user), "Login successful")


@router.post(
    "/refresh",
    response_model=ApiResponse[TokenResponse],
    responses={401: {"description": "Refresh token invalid, expired, revoked or reused"}},
    summary="Exchange a refresh token for a new access token (the refresh token is rotated)",
)
def refresh(data: RefreshRequest, db: Session = Depends(get_db)):
    tokens, user = auth_service.refresh_tokens(db, data.refresh_token)
    return ok(_token_response(tokens, user), "Token refreshed")


@router.post(
    "/logout",
    response_model=ApiResponse[None],
    summary="Revoke the current access token and end the session's refresh tokens",
)
def logout(auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    auth_service.logout_user(db, auth.user, auth.token)
    return ok(None, "Logged out successfully")


@router.get("/me", response_model=ApiResponse[UserRead], summary="Get the current user")
def me(current_user: User = Depends(get_current_user)):
    return ok(UserRead.model_validate(current_user))
