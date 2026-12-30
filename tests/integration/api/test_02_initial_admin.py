"""AIT-02: 初期管理者(認証・認可設計書 8 章)。

目的:
    実 `api` → 実 OpenSearch の上で、初期管理者が要変更で作られ、変更するまで何も使えず、変更した内容が
    `api` の再起動で上書きされないことを確かめる。単体テストでは、compose が渡す初期パスワードと索引、
    nginx の判定、再起動をまたぐ保存を確認できない。

扱うシナリオ: AIT-02
"""

import pytest

from auth_support import (
    ADMIN_PASSWORD,
    ADMIN_USERNAME,
    AUTH_API_PREFIX,
    INITIAL_ADMIN_PASSWORD,
    USERS_INDEX,
    AdminSignIn,
    AuthIndices,
    login,
    login_after_setup,
)
from support import ComposeControl, expect_error, expect_json


def test_the_initial_admin_can_do_nothing_until_the_password_is_changed(
    admin_sign_in: AdminSignIn,
) -> None:
    """【何を確認するか】
    初期パスワードのままの `admin` は、ログインはできるが要変更で、Admin・Search API が 403
    `password_change_required`、View がログイン画面への 302 になること。
    """
    state = admin_sign_in.initial_state
    if state is None:
        pytest.skip("パスワードを変更済みのスタック(--keep の再実行)では観測できない")

    assert state.me == {
        "username": "admin",
        "role": "admin",
        "password_change_required": True,
        "is_guest": False,
    }
    expect_error(state.admin_api, 403, "password_change_required")
    expect_error(state.search_api, 403, "password_change_required")
    for path, response in state.views.items():
        assert response.status_code == 302, f"{path}: {response.status_code}"
        assert response.headers["location"] == f"/account/login?next={path}"


def test_a_restart_of_api_does_not_overwrite_the_changed_password(
    admin_sign_in: AdminSignIn, auth_indices: AuthIndices, compose_control: ComposeControl
) -> None:
    """【何を確認するか】
    `api` を再起動しても `admin` の文書は変わらず、変更後のパスワードと発行済みのセッションが使え、
    初期パスワードは使えないこと。
    """
    before = auth_indices.get(USERS_INDEX, ADMIN_USERNAME)

    with compose_control.stopped("api"):
        pass

    restarted = expect_json(login_after_setup(ADMIN_USERNAME, ADMIN_PASSWORD), 200)
    assert restarted["password_change_required"] is False
    assert auth_indices.get(USERS_INDEX, ADMIN_USERNAME) == before
    expect_error(login(ADMIN_USERNAME, INITIAL_ADMIN_PASSWORD), 401, "invalid_credentials")
    expect_json(admin_sign_in.session.get(f"{AUTH_API_PREFIX}/me"), 200)
