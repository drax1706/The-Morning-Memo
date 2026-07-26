from typing import Annotated

from fastapi import APIRouter, Query

from app.schemas import ConfigName, MemoConfig, Profile
from app.store import get_config


router = APIRouter()


@router.get("/api/config", response_model=MemoConfig)
def read_config(
    profile: Annotated[Profile, Query(description="Config profile: user or admin")],
    name: Annotated[ConfigName, Query(description="Config name: memo")],
) -> MemoConfig:
    return get_config(profile=profile, name=name)
