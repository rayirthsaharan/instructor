"""Password and PIN hashing with scrypt from the standard library."""

from __future__ import annotations

import hashlib
import hmac
import secrets

_N, _R, _P = 2**14, 8, 1
_SALT_BYTES = 16


def _derive(secret: str, salt: bytes) -> bytes:
    """Run scrypt, which is slow on purpose so guessing is expensive."""
    return hashlib.scrypt(secret.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=32)


def hash_secret(secret: str) -> str:
    """Return 'salt:hash' in hex, with a new random salt for every account."""
    salt = secrets.token_bytes(_SALT_BYTES)
    return salt.hex() + ":" + _derive(secret, salt).hex()


def verify_secret(secret: str, stored: str) -> bool:
    """Check a typed secret against a stored hash without leaking timing."""
    try:
        salt_hex, hash_hex = stored.split(":")
        expected = bytes.fromhex(hash_hex)
        salt = bytes.fromhex(salt_hex)
    except ValueError:
        return False
    return hmac.compare_digest(_derive(secret, salt), expected)
