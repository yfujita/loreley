"""利用者の `version`(EP-16〜20 の応答と、EP-19 の条件)。クライアントは中身を解釈しない。

利用者の文書の版に、応答時点の有効な権限の要約を組にする。データソースが登録し直されても文書の
版は変わらないので、版だけでは、編集画面を開いた後の登録し直しに気づけず、そのまま保存すると
新しいデータソースに権限が付く。
"""

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Self

from loreley_api.common.access import GrantedSourceAccess, GrantedSources
from loreley_api.identity import DocumentVersion

_DIGEST_PATTERN = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class UserVersion:
    document: DocumentVersion
    grants_digest: str

    @classmethod
    def of(
        cls,
        document: DocumentVersion,
        source_access: GrantedSourceAccess,
        registrations: Mapping[str, str],
    ) -> Self:
        """`registrations` は、権限のあるデータソースの現在の `registration_id`。"""
        return cls(document, _digest_effective_grants(source_access, registrations))

    @classmethod
    def parse(cls, text: str) -> Self | None:
        document_text, _, digest = text.rpartition(".")
        document = DocumentVersion.parse(document_text)
        if document is None or _DIGEST_PATTERN.fullmatch(digest) is None:
            return None
        return cls(document, digest)

    def __str__(self) -> str:
        return f"{self.document}.{self.grants_digest}"


def _digest_effective_grants(
    source_access: GrantedSourceAccess, registrations: Mapping[str, str]
) -> str:
    # `all` は列挙を持たない。`selected` との切り替えは、文書の版が変わることで分かる。
    effective_ids = (
        source_access.effective(registrations).source_ids
        if isinstance(source_access, GrantedSources)
        else frozenset()
    )
    grants = [(source_id, registrations[source_id]) for source_id in sorted(effective_ids)]
    return hashlib.sha256(json.dumps(grants).encode()).hexdigest()
