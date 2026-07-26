from typing import Annotated

from fastapi import APIRouter, Cookie, Response

from app.auth import SESSION_COOKIE_NAME
from app.auth import login as login_account
from app.auth import logout as logout_account
from app.schemas import LoginRequest, LoginResponse


router = APIRouter()


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, response: Response) -> LoginResponse:
    return login_account(response=response, payload=payload)


@router.post("/logout")
def logout(
    response: Response,
    session: Annotated[str | None, Cookie(alias=SESSION_COOKIE_NAME)] = None,
) -> dict[str, str]:
    return logout_account(response=response, session=session)
