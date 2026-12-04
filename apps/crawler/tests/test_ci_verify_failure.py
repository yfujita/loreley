"""CI 検証用(マージしない): 意図的に失敗する単体テスト。"""


def test_ci_verify_intentional_failure() -> None:
    assert 1 + 1 == 3, "CI 検証用の意図的な失敗"
