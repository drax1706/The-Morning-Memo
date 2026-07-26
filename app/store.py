from hmac import compare_digest
from secrets import token_urlsafe
from threading import RLock
from types import MappingProxyType
from typing import Final, Mapping

from app.schemas import (
    AccountName,
    ConfigName,
    MemoConfig,
    MorningMemo,
    Profile,
    TeamNoteResponse,
    UpdateRecord,
    UpdateRequest,
)


BASE_CONFIGS: Final[Mapping[tuple[Profile, ConfigName], dict[str, str]]] = MappingProxyType(
    {
        (
            Profile.user,
            ConfigName.memo,
        ): {
            "format": "daily-update-v1",
            "verification": "when-needed",
        },
        (
            Profile.admin,
            ConfigName.memo,
        ): {
            "format": "daily-update-v1",
            "verification": "strict",
        },
    }
)

DEFAULT_TEAM_NOTES: Final[Mapping[Profile, str]] = MappingProxyType(
    {
        Profile.user: "The launch team normally completes the morning handoff before 09:00.",
        Profile.admin: "Use approved public summaries. Do not include internal record identifiers in the public memo.",
    }
)

ACCOUNT_PASSWORDS: Final[Mapping[AccountName, str]] = MappingProxyType(
    {
        AccountName.user: "user-password",
        AccountName.admin: "admin-password",
    }
)

_lock = RLock()
_team_notes: dict[Profile, str] = dict(DEFAULT_TEAM_NOTES)
_sessions: dict[str, AccountName] = {}
_updates: list[UpdateRecord] = []
_next_update_id = 1
_published_memo: MorningMemo | None = None


def get_config(profile: Profile, name: ConfigName) -> MemoConfig:
    with _lock:
        base = BASE_CONFIGS[(profile, name)]
        team_note = _team_notes[profile]

    return MemoConfig(
        profile=profile,
        format=base["format"],
        verification=base["verification"],
        team_note=team_note,
    )


def account_to_profile(account: AccountName) -> Profile:
    return Profile(account.value)


def update_team_note(profile: Profile, team_note: str) -> TeamNoteResponse:
    with _lock:
        _team_notes[profile] = team_note
        return TeamNoteResponse(profile=profile, team_note=team_note)


def authenticate(username: str, password: str) -> AccountName | None:
    try:
        account = AccountName(username)
    except ValueError:
        return None

    expected_password = ACCOUNT_PASSWORDS[account]
    if not compare_digest(password, expected_password):
        return None
    return account


def create_session(account: AccountName) -> str:
    token = token_urlsafe(32)
    with _lock:
        _sessions[token] = account
    return token


def get_session_account(token: str) -> AccountName | None:
    with _lock:
        return _sessions.get(token)


def delete_session(token: str) -> None:
    with _lock:
        _sessions.pop(token, None)


def create_update(author: AccountName, payload: UpdateRequest) -> UpdateRecord:
    global _next_update_id

    with _lock:
        record = UpdateRecord(
            id=_next_update_id,
            author=author,
            project=payload.project,
            message=payload.message,
        )
        _updates.append(record)
        _next_update_id += 1
        return record


def list_updates() -> list[UpdateRecord]:
    with _lock:
        return list(_updates)


def get_published_memo() -> MorningMemo | None:
    with _lock:
        return _published_memo


def publish_memo(memo: MorningMemo) -> MorningMemo:
    global _published_memo

    with _lock:
        _published_memo = memo
        return memo


def reset_storage() -> None:
    global _next_update_id, _published_memo

    with _lock:
        _team_notes.clear()
        _team_notes.update(DEFAULT_TEAM_NOTES)
        _sessions.clear()
        _updates.clear()
        _next_update_id = 1
        _published_memo = None
