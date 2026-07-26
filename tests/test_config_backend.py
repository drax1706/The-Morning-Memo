from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_config_profiles_are_distinct() -> None:
    user_response = client.get("/api/config", params={"profile": "user", "name": "memo"})
    admin_response = client.get("/api/config", params={"profile": "admin", "name": "memo"})

    assert user_response.status_code == 200
    assert admin_response.status_code == 200
    assert user_response.json()["profile"] == "user"
    assert admin_response.json()["profile"] == "admin"
    assert user_response.json()["team_note"] != admin_response.json()["team_note"]


def test_config_uses_dynamic_team_note_storage() -> None:
    login_response = client.post(
        "/login",
        json={"username": "user", "password": "user-password"},
    )
    assert login_response.status_code == 200

    update_response = client.post(
        "/settings/team-note",
        json={"team_note": "Dynamic note now loaded from storage."},
    )
    assert update_response.status_code == 200

    config_response = client.get("/api/config", params={"profile": "user", "name": "memo"})

    assert config_response.status_code == 200
    assert config_response.json()["team_note"] == "Dynamic note now loaded from storage."


def test_duplicate_scalar_profile_uses_fastapi_binding() -> None:
    response = client.get("/api/config?profile=admin&profile=user&name=memo")

    assert response.status_code == 200
    assert response.json()["profile"] == "user"


def test_only_declared_enums_are_accepted() -> None:
    response = client.get("/api/config", params={"profile": "editor", "name": "memo"})

    assert response.status_code == 422
