"""OpenSearch の文書 ID になる識別子。形を確かめた値だけを作れる型にする。

`_doc/{id}` に `..` や `/` を含む文字列を渡すと、呼び先のパスが変わりうる。利用者と資格情報の
読み書き(`infrastructure.auth_store`)はこの型だけを受けるので、形を確かめていない値は届かない。
"""

import re
from dataclasses import dataclass, field
from typing import Self

USERNAME_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
INITIAL_ADMIN_USERNAME = "admin"
# 組み込みの匿名の利用者。同じ名前の一般ユーザーがいる環境もあるので、名前だけでは判定しない。
GUEST_USERNAME = "guest"
# `new` は画面のパス `/admin/users/new`(登録画面)と重なるので、`guest` は組み込みの利用者なので、
# 登録できない。
RESERVED_USERNAMES: frozenset[str] = frozenset({"new", GUEST_USERNAME})

# 生のトークンの SHA-256(16 進)。
CREDENTIAL_ID_PATTERN = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Username:
    """利用者の名前(`loreley-users` の `_id`)。形に合わない値では作れない(`ValueError`)。"""

    value: str

    def __post_init__(self) -> None:
        if USERNAME_PATTERN.fullmatch(self.value) is None:
            # 入力欄の取り違えでパスワードが入りうるので、値をメッセージに含めない。
            raise ValueError("invalid username")

    @classmethod
    def parse(cls, text: str) -> Self | None:
        return cls(text) if USERNAME_PATTERN.fullmatch(text) else None

    @property
    def is_reserved(self) -> bool:
        return self.value in RESERVED_USERNAMES

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class CredentialId:
    """資格情報(`loreley-sessions`)の `_id`。"""

    # ハッシュなので生のトークンは分からないが、ログに出す理由もない。
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if CREDENTIAL_ID_PATTERN.fullmatch(self.value) is None:
            raise ValueError("invalid credential id")
