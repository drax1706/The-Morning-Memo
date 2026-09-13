import os

import httpx
import pytest

from tests.integration_stack import BASE_URL, fresh_stack

pytestmark = [
    pytest.mark.integration,
    pytest.mark.organizer,
    pytest.mark.skipif(
        os.getenv("RUN_ORGANIZER_E2E") != "1",
        reason="set RUN_ORGANIZER_E2E=1 to run organizer Docker/Nginx tests",
    ),
]


def test_duplicate_profile_response_is_cached_under_admin_key() -> None:
    fresh_stack()

    with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as client:
        poison = client.get("/api/config?profile=admin&profile=user&name=memo")

        assert poison.status_code == 200
        assert "X-Cache-Status" not in poison.headers
        assert poison.json()["profile"] == "user"

        cached = client.get("/api/config?profile=admin&name=memo")

        assert cached.status_code == 200
        assert "X-Cache-Status" not in cached.headers
        assert cached.json() == poison.json()
        assert cached.json()["profile"] == "user"
