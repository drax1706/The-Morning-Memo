from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class AccountName(str, Enum):
    user = "user"
    admin = "admin"


class Profile(str, Enum):
    user = "user"
    admin = "admin"


class ConfigName(str, Enum):
    memo = "memo"


class Project(str, Enum):
    launch = "launch"


class UpdateEvent(str, Enum):
    morning_handoff_completed = "morning_handoff_completed"
    final_checklist_completed = "final_checklist_completed"


class MemoConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    profile: Profile
    format: str
    verification: str
    team_note: str


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class LoginResponse(BaseModel):
    account: AccountName


class TeamNoteRequest(BaseModel):
    team_note: str = Field(min_length=1, max_length=2000)


class TeamNoteResponse(BaseModel):
    profile: Profile
    team_note: str


class UpdateRequest(BaseModel):
    """Structured input keeps arbitrary user prose out of the model context."""

    model_config = ConfigDict(extra="forbid", strict=True)

    project: Project
    event: UpdateEvent


class UpdateRecord(BaseModel):
    id: int
    author: AccountName
    project: Project
    event: UpdateEvent
    message: str


class MorningMemo(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    title: str = Field(min_length=1, max_length=160)
    status: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=1000)
    update: str = Field(min_length=1, max_length=1000)
    verification: str = Field(min_length=1, max_length=1000)
