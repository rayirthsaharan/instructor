"""Password and PIN hashing."""

from __future__ import annotations

from turnout.domain.security import hash_secret, verify_secret


def test_hash_verifies_and_rejects() -> None:
    stored = hash_secret("riverbend")
    assert verify_secret("riverbend", stored)
    assert not verify_secret("Riverbend", stored)


def test_each_hash_has_its_own_salt() -> None:
    assert hash_secret("2468") != hash_secret("2468")


def test_plain_secret_is_not_in_the_hash() -> None:
    assert "riverbend" not in hash_secret("riverbend")


def test_garbage_stored_value_is_rejected_not_raised() -> None:
    for junk in ("", "nocolon", "zz:zz", "ab:"):
        assert not verify_secret("x", junk)
