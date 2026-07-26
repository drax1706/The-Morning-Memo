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
    project: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=2000)


class UpdateRecord(BaseModel):
    id: int
    author: AccountName
    project: str
    message: str


class MorningMemo(BaseModel):
    title: str
    status: str
    summary: str
    update: str
    verification: str
