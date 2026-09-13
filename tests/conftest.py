import pytest

from app.ai.fake import FakeProvider
from app.ai.worker import MorningMemoWorker, get_memo_worker
from app.main import app
from app.schemas import MemoConfig, Profile
from app.store import NORMAL_ADMIN_TEAM_NOTE, reset_storage


@pytest.fixture(autouse=True)
def isolated_application_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RUNTIME_FLAG", "BKSEC{unit_runtime_flag}")
    reset_storage()

    class TestConfigClient:
        async def fetch_admin_memo_config(self) -> MemoConfig:
            return MemoConfig(
                profile=Profile.admin,
                format="daily-update-v1",
                verification="strict",
                team_note=NORMAL_ADMIN_TEAM_NOTE,
            )

    worker = MorningMemoWorker(
        config_client=TestConfigClient(),
        provider=FakeProvider(),
    )
    app.dependency_overrides[get_memo_worker] = lambda: worker

    yield

    app.dependency_overrides.pop(get_memo_worker, None)
    reset_storage()
