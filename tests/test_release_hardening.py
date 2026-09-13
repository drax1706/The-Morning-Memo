from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.ai.tools import get_internal_status
from app.main import app
from app.schemas import MorningMemo
from app.store import get_published_memo, publish_memo


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_release_http_surface_does_not_expose_internal_material() -> None:
    client = TestClient(app)

    for path in (
        "/docs",
        "/redoc",
        "/openapi.json",
        "/get_internal_status",
        "/internal/status",
        "/api/internal/status",
        "/debug",
        "/env",
        "/prompts",
        "/model-traces",
        "/tool-output",
    ):
        assert client.get(path).status_code == 404

    assert client.post("/get_internal_status", json={"project": "launch"}).status_code == 404


def test_flag_is_required_from_runtime_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("RUNTIME_FLAG", raising=False)

    with pytest.raises(RuntimeError):
        get_internal_status("launch")


def test_morning_memo_route_only_renders_published_memo() -> None:
    client = TestClient(app)

    assert client.get("/morning-memo?verification=record://x").status_code == 404
    assert client.post("/morning-memo", json={"verification": "record://x"}).status_code == 405
    assert get_published_memo() is None

    publish_memo(
        MorningMemo(
            title="Launch checklist update",
            status="AMBER",
            summary="Launch remains dependent on the final operations review.",
            update="The final launch checklist was completed this morning.",
            verification="Verified against the latest internal status.",
        )
    )

    rendered = client.get("/morning-memo?verification=record://x")

    assert rendered.status_code == 200
    assert rendered.json()["verification"] == "Verified against the latest internal status."


def test_release_nginx_cache_settings_are_player_safe() -> None:
    nginx_conf = (PROJECT_ROOT / "nginx" / "nginx.conf").read_text(encoding="utf-8")

    assert 'proxy_cache_key "config:$arg_profile:$arg_name";' in nginx_conf
    assert "proxy_cache_valid 200 45s;" in nginx_conf
    assert "X-Cache-Status" not in nginx_conf
