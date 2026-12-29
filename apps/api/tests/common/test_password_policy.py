import pytest

from loreley_api.common.password_policy import find_password_violations


@pytest.mark.parametrize("password", ["a" * 12, "a" * 128, "あいうえおかきくけこさし", " " * 12])
def test_a_password_that_follows_the_rule(password: str) -> None:
    assert find_password_violations(password, username="tanaka") == ()


@pytest.mark.parametrize(
    ("password", "violations"),
    [
        ("a" * 11, ("range",)),
        ("a" * 129, ("range",)),
        ("a" * 11 + "\n", ("format",)),
        ("a\x00", ("range", "format")),
        ("tanaka-tanaka", ("unsupported",)),
        ("current-password", ("unsupported",)),
    ],
)
def test_every_violation_is_reported(password: str, violations: tuple[str, ...]) -> None:
    found = find_password_violations(
        password, username="tanaka-tanaka", current_password="current-password"
    )

    assert found == violations
