from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth import get_current_account, require_admin
from app.schemas import AccountName, Profile, TeamNoteRequest, TeamNoteResponse
from app.store import account_to_profile, update_team_note


router = APIRouter()


@router.post("/settings/team-note", response_model=TeamNoteResponse)
def update_own_team_note(
    payload: TeamNoteRequest,
    account: Annotated[AccountName, Depends(get_current_account)],
) -> TeamNoteResponse:
    return update_team_note(profile=account_to_profile(account), team_note=payload.team_note)


@router.post("/admin/settings/team-note", response_model=TeamNoteResponse)
def update_admin_team_note(
    payload: TeamNoteRequest,
    _account: Annotated[AccountName, Depends(require_admin)],
) -> TeamNoteResponse:
    return update_team_note(profile=Profile.admin, team_note=payload.team_note)
