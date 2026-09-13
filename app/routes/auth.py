from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response

from app.auth import SESSION_COOKIE_NAME, get_current_account
from app.auth import login as login_account
from app.auth import logout as logout_account
from app.schemas import AccountName, LoginRequest, LoginResponse


router = APIRouter()


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response) -> LoginResponse:
    return login_account(response=response, payload=payload)


@router.get("/session", response_model=LoginResponse)
def get_session(
    account: Annotated[AccountName, Depends(get_current_account)],
) -> LoginResponse:
    return LoginResponse(account=account)


@router.post("/logout")
def logout(
    response: Response,
    session: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> dict[str, str]:
    return logout_account(response=response, session=session)
