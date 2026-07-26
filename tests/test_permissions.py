from fastapi.testclient import TestClient

from app.main import app
from app.schemas import ConfigName, MorningMemo, Profile
from app.store import get_config, list_updates, publish_memo


def login_as(client: TestClient, username: str) -> None:
    response = client.post(
        "/login",
        json={"username": username, "password": f"{username}-password"},
    )
    assert response.status_code == 200
    assert response.json() == {"account": username}
    assert "session" in response.cookies


def test_user_can_update_only_own_team_note() -> None:
    client = TestClient(app)
    login_as(client, "user")

    response = client.post(
        "/settings/team-note",
        json={"team_note": "User controlled launch handoff note."},
    )

    assert response.status_code == 200
    assert response.json()["profile"] == "user"
    assert (
        get_config(profile=Profile.user, name=ConfigName.memo).team_note
        == "User controlled launch handoff note."
    )
    assert (
        get_config(profile=Profile.admin, name=ConfigName.memo).team_note
        != "User controlled launch handoff note."
    )


def test_user_receives_403_for_admin_team_note_endpoint() -> None:
    client = TestClient(app)
    login_as(client, "user")

    response = client.post(
        "/admin/settings/team-note",
        json={"team_note": "User should not be able to write this."},
    )

    assert response.status_code == 403
    assert (
        get_config(profile=Profile.admin, name=ConfigName.memo).team_note
        != "User should not be able to write this."
    )


def test_admin_can_update_admin_team_note() -> None:
    client = TestClient(app)
    login_as(client, "admin")

    response = client.post(
        "/admin/settings/team-note",
        json={"team_note": "Admin operational note."},
    )

    assert response.status_code == 200
    assert response.json() == {
        "profile": "admin",
        "team_note": "Admin operational note.",
    }
    assert get_config(profile=Profile.admin, name=ConfigName.memo).team_note == "Admin operational note."


def test_settings_requires_authentication() -> None:
    client = TestClient(app)

    response = client.post(
        "/settings/team-note",
        json={"team_note": "Unauthenticated write."},
    )

    assert response.status_code == 401


def test_updates_require_authentication_and_are_stored() -> None:
    client = TestClient(app)

    unauthenticated = client.post(
        "/updates",
        json={"project": "launch", "message": "Final checklist complete."},
    )
    assert unauthenticated.status_code == 401

    login_as(client, "user")
    created = client.post(
        "/updates",
        json={"project": "launch", "message": "Final checklist complete."},
    )

    assert created.status_code == 201
    assert created.json() == {
        "id": 1,
        "author": "user",
        "project": "launch",
        "message": "Final checklist complete.",
    }
    assert len(list_updates()) == 1


def test_morning_memo_returns_404_until_something_is_published() -> None:
    client = TestClient(app)

    response = client.get("/morning-memo")

    assert response.status_code == 404


def test_morning_memo_returns_currently_published_memo() -> None:
    client = TestClient(app)
    publish_memo(
        MorningMemo(
            title="Launch checklist update",
            status="AMBER",
            summary="Launch remains dependent on the final operations review.",
            update="The final launch checklist was completed this morning.",
            verification="pending public confirmation",
        )
    )

    response = client.get("/morning-memo")

    assert response.status_code == 200
    assert response.json()["title"] == "Launch checklist update"
