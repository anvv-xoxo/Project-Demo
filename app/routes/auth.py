from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES
from app.db.database import get_session
from app.db.models import UserRow
from app.auth import _unauthorized, get_current_user
from app.schemas import LoginRequest, TokenResponse, UserResponse
from app.security import create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    session: Annotated[Session, Depends(get_session, scope="function")],
) -> TokenResponse:
    user = session.scalar(select(UserRow).where(UserRow.username == payload.username))
    stored_hash = user.hashed_password if user is not None else None
    password_matches = verify_password(payload.password, stored_hash)
    if user is None or not user.is_active or not password_matches:
        raise _unauthorized()

    return TokenResponse(
        access_token=create_access_token(user.username),
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UserResponse)
def get_profile(
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserResponse:
    return UserResponse.model_validate(current_user)