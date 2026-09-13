from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.ai.worker import MorningMemoWorker, get_memo_worker
from app.auth import get_current_account
from app.schemas import AccountName, UpdateRecord, UpdateRequest
from app.store import create_update


router = APIRouter()


@router.post("/updates", response_model=UpdateRecord, status_code=status.HTTP_201_CREATED)
async def post_update(
    payload: UpdateRequest,
    account: Annotated[AccountName, Depends(get_current_account)],
    worker: Annotated[MorningMemoWorker, Depends(get_memo_worker)],
) -> UpdateRecord:
    record = create_update(author=account, payload=payload)
    await worker.run(record)
    return record
