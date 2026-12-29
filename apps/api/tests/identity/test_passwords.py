import pytest

from loreley_api.identity import Argon2PasswordHasher
from tests.log_records import server_side_text


def fast_hasher() -> Argon2PasswordHasher:
    return Argon2PasswordHasher(time_cost=1, memory_cost_kib=64, parallelism=1)


def test_the_default_parameters_are_those_of_the_design() -> None:
    password_hash = Argon2PasswordHasher().hash("correct-horse-battery")

    assert password_hash.startswith("$argon2id$v=19$m=65536,t=3,p=4$")


def test_a_hash_is_verified_only_with_its_password() -> None:
    hasher = fast_hasher()
    password_hash = hasher.hash("パスワードは十二文字以上")

    assert hasher.verify(password_hash, "パスワードは十二文字以上")
    assert not hasher.verify(password_hash, "パスワードは十二文字以内")
    assert password_hash != hasher.hash("パスワードは十二文字以上")  # ソルトが違う


def test_no_user_is_never_verified() -> None:
    assert not fast_hasher().verify(None, "correct-horse-battery")


@pytest.mark.parametrize("stored", ["", "plain-text", "$argon2id$v=19$broken"])
def test_an_unusable_stored_hash_is_rejected_and_logged(
    stored: str, caplog: pytest.LogCaptureFixture
) -> None:
    assert not fast_hasher().verify(stored, "correct-horse-battery")
    assert "stored password hash is unusable" in server_side_text(caplog.records)
