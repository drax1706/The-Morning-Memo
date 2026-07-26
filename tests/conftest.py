import pytest

from app.store import reset_storage


@pytest.fixture(autouse=True)
def reset_in_memory_storage() -> None:
    reset_storage()
