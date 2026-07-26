from hmac import compare_digest
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Response, status

from app.schemas import AccountName, LoginRequest, LoginResponse
from app.store import create_session, delete_session, get_session_account
from app.store import authenticate as authenticate_credentials


SESSION_COOKIE_NAME = "session"
SESSION_MAX_AGE_SECONDS = 60 * 60


def login(response: Response, payload: LoginRequest) -> LoginResponse:
    account = authenticate_credentials(payload.username, payload.password)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid credentials",
        )

    token = create_session(account)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
    )
    return LoginResponse(account=account)


def logout(response: Response, session: str | None) -> dict[str, str]:
    if session:
        delete_session(session)
    response.delete_cookie(SESSION_COOKIE_NAME)
    return {"status": "ok"}


SessionCookie = Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)]


def get_current_account(session: SessionCookie = None) -> AccountName:
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="authentication required",
        )

    account = get_session_account(session)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid session",
        )
    return account


def require_admin(account: Annotated[AccountName, Depends(get_current_account)]) -> AccountName:
    if not compare_digest(account.value, AccountName.admin.value):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="admin account required",
        )
    return account
