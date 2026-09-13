"""Salted password verification for the process-local challenge accounts."""

from dataclasses import dataclass, field
from hashlib import scrypt
from hmac import compare_digest
from secrets import token_bytes


# OWASP's scrypt N=2^14, r=8, p=5 profile uses approximately 16 MiB.
SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 5
SCRYPT_MAXMEM = 64 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class PasswordHash:
    salt: bytes = field(repr=False)
    digest: bytes = field(repr=False)


def _derive(password: str, salt: bytes) -> bytes:
    return scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        maxmem=SCRYPT_MAXMEM,
        dklen=32,
    )


def hash_password(password: str) -> PasswordHash:
    salt = token_bytes(16)
    return PasswordHash(salt=salt, digest=_derive(password, salt))


def verify_password(password: str, password_hash: PasswordHash) -> bool:
    return compare_digest(_derive(password, password_hash.salt), password_hash.digest)
