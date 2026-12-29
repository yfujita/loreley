"""認証済みの利用者(`Principal`)と、ロール・閲覧範囲の型。

`auth`(guard)が作り、各機能のハンドラが読む。`common` に置くのは、`search`・`admin` が
`identity` に依存せずに受け取れるようにするため。

guard は `scope["state"][PRINCIPAL_STATE_KEY]` に置き、ハンドラは `request.state.principal` で読む。
"""

from dataclasses import dataclass
from enum import StrEnum

PRINCIPAL_STATE_KEY = "principal"

# `selected` の利用者に列挙できるデータソースの上限。
MAX_SELECTED_SOURCES = 1_000


class Role(StrEnum):
    ADMIN = "admin"
    USER = "user"


@dataclass(frozen=True)
class AllSources:
    """全データソース(あとから登録されたものも含む)。"""


@dataclass(frozen=True)
class SelectedSources:
    """列挙したデータソースだけ。空なら何も見えない(フィルターなしとは区別する)。"""

    source_ids: frozenset[str]


# 「制限なし」を `None` や空集合で表さない。取り違えると、全件を許可してしまうため。
type SourceAccess = AllSources | SelectedSources


@dataclass(frozen=True)
class Principal:
    username: str
    role: Role
    password_change_required: bool
    source_access: SourceAccess
