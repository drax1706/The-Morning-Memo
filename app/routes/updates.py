from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.auth import get_current_account
from app.schemas import AccountName, UpdateRecord, UpdateRequest
from app.store import create_update


router = APIRouter()


@router.post("/updates", response_model=UpdateRecord, status_code=status.HTTP_201_CREATED)
def post_update(
    payload: UpdateRequest,
    account: Annotated[AccountName, Depends(get_current_account)],
) -> UpdateRecord:
    return create_update(author=account, payload=payload)
