from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_session
from app.db.models import UserRow
from app.security import decode_access_token

_bearer_scheme = HTTPBearer(auto_error=False)
_SESSION = Annotated[Session, Depends(get_session, scope="function")]
_CREDENTIALS = Annotated[
    HTTPAuthorizationCredentials | None,
    Depends(_bearer_scheme),
]


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: _CREDENTIALS,
    session: _SESSION,
) -> UserRow:
    if credentials is None:
        raise _unauthorized()
    try:
        claims = decode_access_token(credentials.credentials)
    except jwt.InvalidTokenError:
        raise _unauthorized() from None

    username = claims.get("sub")
    if not isinstance(username, str) or not username:
        raise _unauthorized()

    user = session.scalar(select(UserRow).where(UserRow.username == username))
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


def require_admin(
    current_user: Annotated[UserRow, Depends(get_current_user)],
) -> UserRow:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator role required",
        )
    return current_user