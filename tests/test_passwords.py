from pathlib import Path
import subprocess
import sys

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.passwords import PasswordHash, hash_password, verify_password
from app.schemas import AccountName
from app.store import ACCOUNT_PASSWORD_HASHES


def test_hash_uses_unique_salts_and_verifies_unicode_passwords() -> None:
    password = "mật khẩu thử nghiệm 🔑"
    first = hash_password(password)
    second = hash_password(password)

    assert first.salt != second.salt
    assert first.digest != second.digest
    assert verify_password(password, first)
    assert verify_password(password, second)
    assert not verify_password("mật khẩu sai 🔑", first)
    assert repr(first) == "PasswordHash()"


def test_accounts_retain_only_password_hashes() -> None:
    assert all(isinstance(value, PasswordHash) for value in ACCOUNT_PASSWORD_HASHES.values())
    assert verify_password("user-password", ACCOUNT_PASSWORD_HASHES[AccountName.user])
    assert not verify_password("admin-password", ACCOUNT_PASSWORD_HASHES[AccountName.admin])


def test_public_user_can_still_log_in() -> None:
    client = TestClient(app)
    response = client.post(
        "/login", json={"username": "user", "password": "user-password"}
    )

    assert response.status_code == 200
    assert response.json() == {"account": "user"}
    assert "session" in response.cookies


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("admin", "admin-password"),
        ("admin", "user-password"),
        ("user", "wrong-password"),
        ("user", "mật khẩu sai 🔑"),
        ("admin", "mật khẩu sai 🔑"),
        ("unknown", "user-password"),
    ],
)
def test_invalid_credentials_fail_without_creating_session(username: str, password: str) -> None:
    client = TestClient(app)
    response = client.post("/login", json={"username": username, "password": password})

    assert response.status_code == 401
    assert response.json() == {"detail": "invalid credentials"}
    assert "session" not in response.cookies


def test_admin_password_is_random_on_each_process_startup() -> None:
    # Observe only a one-way fingerprint before hashing in two fresh processes.
    # Comparing stored hashes alone would also pass for a fixed, freshly salted password.
    script = """
from hashlib import sha256
import app.passwords

original_hash_password = app.passwords.hash_password

def observe_hash(password):
    if password != "user-password":
        print(sha256(password.encode("utf-8")).hexdigest())
    return original_hash_password(password)

app.passwords.hash_password = observe_hash
import app.store
"""
    fingerprints = [
        subprocess.run(
            [sys.executable, "-c", script],
            cwd=Path(__file__).resolve().parents[1],
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        ).stdout.strip()
        for _ in range(2)
    ]

    assert all(len(value) == 64 and int(value, 16) >= 0 for value in fingerprints)
    assert fingerprints[0] != fingerprints[1]
