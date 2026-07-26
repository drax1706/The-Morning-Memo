import os

import httpx
import pytest


pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.getenv("RUN_NGINX_INTEGRATION") != "1",
        reason="set RUN_NGINX_INTEGRATION=1 and start docker compose first",
    ),
]


BASE_URL = os.getenv("MORNING_MEMO_BASE_URL", "http://127.0.0.1:8080")


def test_duplicate_profile_response_is_cached_under_admin_key() -> None:
    with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as client:
        poison = client.get("/api/config?profile=admin&profile=user&name=memo")

        assert poison.status_code == 200
        assert poison.headers["X-Cache-Status"] == "MISS"
        assert poison.json()["profile"] == "user"

        cached = client.get("/api/config?profile=admin&name=memo")

        assert cached.status_code == 200
        assert cached.headers["X-Cache-Status"] == "HIT"
        assert cached.json() == poison.json()
        assert cached.json()["profile"] == "user"
