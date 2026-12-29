import hashlib

import pytest

from loreley_api.identity.tokens import (
    credential_id_of,
    generate_api_token,
    generate_auth_version,
    generate_session_token,
)


def test_the_generated_tokens_have_the_expected_form() -> None:
    session_token, api_token = generate_session_token(), generate_api_token()

    assert len(session_token) == 43
    assert api_token.startswith("lrly_") and len(api_token) == 48
    for token in (session_token, api_token):
        assert credential_id_of(token).value == hashlib.sha256(token.encode()).hexdigest()
    assert len(generate_auth_version()) == 32
    assert generate_session_token() != session_token


@pytest.mark.parametrize(
    "token",
    ["", "a" * 42, "a" * 44, "lrly_" + "a" * 42, "xxxx_" + "a" * 43, "a" * 42 + "/", "あ" * 43],
)
def test_a_value_of_another_form_is_not_a_token(token: str) -> None:
    assert credential_id_of(token) is None
