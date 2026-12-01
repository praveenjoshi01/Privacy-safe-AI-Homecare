"""Login for the demo: salted scrypt hashes in `users.yaml`, random tokens in memory.

Passwords are not kept in the record store, the domain or `config.yaml`.
The file matches the store's users by login name only.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from pathlib import Path

import yaml

USERS_FILE = Path(__file__).with_name("users.yaml")
TOKEN_LIFETIME_SECONDS = 8 * 60 * 60
_N, _R, _P = 2**14, 8, 1


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return "scrypt${}${}".format(
        base64.b64encode(salt).decode(), base64.b64encode(digest).decode()
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
    except ValueError:
        return False
    actual = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P)
    return hmac.compare_digest(actual, expected)


class Credentials:
    """Checks a password against the hash file."""

    def __init__(self, hashes: dict[str, str]) -> None:
        self._hashes = hashes

    @classmethod
    def load(cls, path: Path = USERS_FILE) -> Credentials:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return cls({str(k): str(v) for k, v in (raw.get("users") or {}).items()})

    def check(self, username: str, password: str) -> bool:
        stored = self._hashes.get(username)
        if stored is None:
            # Spend the same time as a real check, so a wrong name is not faster.
            verify_password(password, hash_password("x", b"0" * 16))
            return False
        return verify_password(password, stored)


class TokenStore:
    """Random tokens kept in memory. A restart logs everybody out."""

    def __init__(self, lifetime: float = TOKEN_LIFETIME_SECONDS, clock=time.monotonic) -> None:
        self._lifetime = lifetime
        self._clock = clock
        self._tokens: dict[str, tuple[str, float]] = {}

    def issue(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        self._tokens[token] = (user_id, self._clock() + self._lifetime)
        return token

    def user_id(self, token: str) -> str | None:
        found = self._tokens.get(token)
        if found is None:
            return None
        user_id, expires = found
        if self._clock() >= expires:
            del self._tokens[token]
            return None
        return user_id

    def revoke(self, token: str) -> None:
        self._tokens.pop(token, None)
