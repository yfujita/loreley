"""パスワードの規則(純粋関数)。

起動時の設定の検証(初期パスワード)と、API の入力の検証が同じ規則を使うので、`common` に置く。
"""

import unicodedata
from typing import Literal

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128
# ローカル構成で、初期パスワードを指定しないときの値(規則の唯一の例外)。
DEFAULT_INITIAL_ADMIN_PASSWORD = "admin"

# API の 400 の `reason` にそのまま使う値。
PasswordViolation = Literal["range", "format", "unsupported"]


def find_password_violations(
    password: str, *, username: str, current_password: str | None = None
) -> tuple[PasswordViolation, ...]:
    """新しいパスワードの違反をすべて返す(なければ空)。入力は加工しない。

    `range`: 長さ(コードポイント数)、`format`: 制御文字・対にならないサロゲート(UTF-8 にできず、
    ハッシュの計算が失敗する)、`unsupported`: ユーザー名と同じ、または `current_password`
    (本人の変更のときに渡す)と同じ。
    """
    violations: list[PasswordViolation] = []
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        violations.append("range")
    if any(unicodedata.category(character) in ("Cc", "Cs") for character in password):
        violations.append("format")
    if password in (username, current_password):
        violations.append("unsupported")
    return tuple(violations)
