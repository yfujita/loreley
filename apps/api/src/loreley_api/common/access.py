"""認証済みの利用者(`Principal`)と、ロール・閲覧範囲の型。

`auth`(guard)が作り、各機能のハンドラが読む。`common` に置くのは、`search`・`admin` が
`identity` に依存せずに受け取れるようにするため。

guard は `scope["state"][PRINCIPAL_STATE_KEY]` に置き、ハンドラは `request.state.principal` で読む。

閲覧範囲は 2 段に分ける。利用者に保存するのは、データソースの ID と、付けた時点の
`registration_id` の組(`GrantedSourceAccess`)。`registration_id` は Crawler がデータソースを
新規に登録するたびに変えるので、削除して同じ ID で登録し直すと、古い権限は一致しなくなる。
検索に使えるのは、現在の値と照合した後の `SourceAccess` だけ。
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

PRINCIPAL_STATE_KEY = "principal"

# `selected` の利用者に列挙できるデータソースの上限。
MAX_SELECTED_SOURCES = 1_000

# `registration_id` を持たない(この項目の導入前に登録した)データソースの値。再登録すると必ず
# 空でない値になる。
MISSING_REGISTRATION_ID = ""


def read_registration_id(source: Mapping[str, object]) -> str | None:
    """データソース設定の現在の `registration_id`。`None` は読めない値(どの権限にも一致しない)。"""
    value = source.get("registration_id")
    if value is None:
        return MISSING_REGISTRATION_ID
    return value if isinstance(value, str) else None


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


@dataclass(frozen=True)
class SourceGrant:
    """データソース 1 件の閲覧権限。`registration_id` は付けた時点の値。"""

    source_id: str
    registration_id: str


@dataclass(frozen=True)
class GrantedSources:
    """利用者に保存した権限。データソースが登録し直された分は、残っていても効かない。"""

    grants: frozenset[SourceGrant]

    def effective(self, current_registrations: Mapping[str, str]) -> SelectedSources:
        """`current_registrations`(存在するデータソースの `source_id` → `registration_id`)で、
        有効な権限だけにする。
        """
        return SelectedSources(
            frozenset(
                grant.source_id
                for grant in self.grants
                if current_registrations.get(grant.source_id) == grant.registration_id
            )
        )


# 「制限なし」を `None` や空集合で表さない。取り違えると、全件を許可してしまうため。
type SourceAccess = AllSources | SelectedSources
type GrantedSourceAccess = AllSources | GrantedSources


@dataclass(frozen=True)
class Principal:
    username: str
    role: Role
    password_change_required: bool
    source_access: GrantedSourceAccess
    # 資格情報のない利用者(組み込みの guest)。
    is_guest: bool = False
