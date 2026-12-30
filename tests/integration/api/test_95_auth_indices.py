"""AIT-95: 実行中に認証の索引が消えたとき(認証・認可設計書 4.3)。最後に実行し、索引を元に戻す。

目的:
    索引がないときは 503 になり(利用者の索引がなければ、guest で処理するはずの要求も許可しない)、
    compose の `action.auto_create_index` の除外が効いて、索引が自動で
    作り直されない(マッピングの合わない索引ができない)ことを確かめる。compose の環境変数が実際の
    OpenSearch の設定になることは、実機でしか確認できない。

扱うシナリオ: AIT-95
"""

import pytest

from auth_support import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    AUTH_API_PREFIX,
    SESSIONS_INDEX,
    USERS_INDEX,
    AdminSignIn,
    AuthIndices,
    fetch,
    login,
)
from support import SEARCH_API_PREFIX, expect_error, expect_json


@pytest.mark.parametrize(
    ("index", "schema_file", "visitor_status"),
    # guest の判定はセッションの索引を読まない。
    [(SESSIONS_INDEX, "sessions.json", 200), (USERS_INDEX, "users.json", 503)],
)
def test_a_missing_index_is_unavailable_and_is_not_created_automatically(
    admin_sign_in: AdminSignIn,
    auth_indices: AuthIndices,
    index: str,
    schema_file: str,
    visitor_status: int,
) -> None:
    me_path = f"{AUTH_API_PREFIX}/me"
    saved = auth_indices.documents(index)
    auth_indices.delete_index(index)
    try:
        expect_error(admin_sign_in.session.get(me_path), 503, "unavailable")
        expect_error(login(ADMIN_USERNAME, ADMIN_PASSWORD), 503, "unavailable")
        assert fetch(f"{SEARCH_API_PREFIX}/sources").status_code == visitor_status
        written = auth_indices.try_write(index, "probe")
        assert written.status_code == 404, written.text
        assert "index_not_found_exception" in written.text
        assert not auth_indices.exists(index)
    finally:
        auth_indices.restore(index, schema_file, saved)

    expect_json(admin_sign_in.session.get(me_path), 200)
