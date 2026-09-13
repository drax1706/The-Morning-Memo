from fastapi.testclient import TestClient

from app.main import app


def test_login_and_workspace_are_separate_surfaces() -> None:
    client = TestClient(app)

    login_page = client.get("/")
    assert login_page.status_code == 200
    assert 'id="loginForm"' in login_page.text
    assert 'id="teamNote"' not in login_page.text

    for path in (
        "/workspace",
        "/workspace/team-note",
        "/workspace/updates",
        "/workspace/memo",
    ):
        workspace_page = client.get(path)
        assert workspace_page.status_code == 200
        assert 'id="appShell"' in workspace_page.text
        assert 'id="loginForm"' not in workspace_page.text


def test_session_endpoint_tracks_login_and_logout() -> None:
    client = TestClient(app)

    assert client.get("/session").status_code == 401

    login = client.post(
        "/login",
        json={"username": "user", "password": "user-password"},
    )
    assert login.status_code == 200
    assert client.get("/session").json() == {"account": "user"}

    logout = client.post("/logout")
    assert logout.status_code == 200
    assert client.get("/session").status_code == 401
