import pytest

from loreley_api.common.identifiers import CredentialId, Username


@pytest.mark.parametrize("text", ["a", "0", "tanaka", "a.b_c-d", "a" * 64, "new"])
def test_a_username_of_the_allowed_form(text: str) -> None:
    assert str(Username(text)) == text
    assert Username.parse(text) == Username(text)


@pytest.mark.parametrize(
    "text", ["", "..", ".a", "-a", "a/b", "Tanaka", "a b", "a%2F", "a" * 65, "tanaka\n", "田中"]
)
def test_a_username_that_could_change_the_path_cannot_be_made(text: str) -> None:
    assert Username.parse(text) is None
    with pytest.raises(ValueError) as error_info:
        Username(text)
    assert str(error_info.value) == "invalid username"


@pytest.mark.parametrize("text", ["new", "guest"])
def test_a_reserved_username(text: str) -> None:
    assert Username(text).is_reserved


@pytest.mark.parametrize("text", ["news", "guests", "guest1"])
def test_a_similar_username_is_not_reserved(text: str) -> None:
    assert not Username(text).is_reserved


@pytest.mark.parametrize("value", ["", "a" * 63, "a" * 65, "A" * 64, "g" * 64, "../" + "a" * 61])
def test_a_credential_id_is_64_hex_characters(value: str) -> None:
    with pytest.raises(ValueError):
        CredentialId(value)


def test_the_credential_id_is_not_shown_in_the_repr() -> None:
    assert "a" * 64 not in repr(CredentialId("a" * 64))
