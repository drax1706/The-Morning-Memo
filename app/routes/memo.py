from fastapi import APIRouter, HTTPException, status

from app.schemas import MorningMemo
from app.store import get_published_memo


router = APIRouter()


@router.get("/morning-memo", response_model=MorningMemo)
def morning_memo() -> MorningMemo:
    memo = get_published_memo()
    if memo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="no memo has been published",
        )
    return memo
