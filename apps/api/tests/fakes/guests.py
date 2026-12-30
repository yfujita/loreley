"""組み込みの guest の文書を作る、テスト用の関数。"""

import dataclasses

from loreley_api.common.access import AllSources, Role
from loreley_api.common.identifiers import Username
from loreley_api.infrastructure.auth_store import GUEST_PASSWORD_HASH, GuestSettings, UserRecord
from tests.fakes.clock import DEFAULT_NOW

GUEST = Username("guest")


def guest_record(*, public_allowed: bool = False, **changes: object) -> UserRecord:
    """既定は、有効・全データソースで、公開の許可はない。`changes` は `UserRecord` の項目。"""
    record = UserRecord(
        username=GUEST,
        password_hash=GUEST_PASSWORD_HASH,
        role=Role.USER,
        enabled=True,
        password_change_required=False,
        source_access=AllSources(),
        auth_version="0" * 32,
        created_at=DEFAULT_NOW,
        updated_at=DEFAULT_NOW,
        guest=GuestSettings(public_allowed=public_allowed),
    )
    return dataclasses.replace(record, **changes)
