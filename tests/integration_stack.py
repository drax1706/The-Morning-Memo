import os
import subprocess
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
BASE_URL = os.getenv("MORNING_MEMO_BASE_URL", "http://127.0.0.1:8080")
RUNTIME_FLAG = os.getenv("RUNTIME_FLAG", "BKSEC{organizer_test_flag}")


def fresh_stack() -> None:
    _compose("down", "--volumes", "--remove-orphans")
    _compose("up", "--build", "-d", "--wait")


def _compose(*args: str) -> None:
    env = os.environ.copy()
    env["RUNTIME_FLAG"] = RUNTIME_FLAG
    result = subprocess.run(
        ["docker", "compose", *args],
        cwd=PROJECT_ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if result.returncode != 0:
        raise RuntimeError(f"docker compose {' '.join(args)} failed")
