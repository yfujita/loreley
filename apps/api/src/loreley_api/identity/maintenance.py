"""初期管理者と組み込みの guest の作成、期限切れの資格情報の掃除(背景のスレッド 1 本)。

OpenSearch が落ちていても `api` は起動するので、準備は起動後に、できるまで繰り返す。
準備が終わるまで、guard は Auth・Admin・Search API を 503 `setup_incomplete` にする。
"""

import logging
import threading

from loreley_api.common.access import AllSources, Role
from loreley_api.common.clock import Clock
from loreley_api.common.identifiers import INITIAL_ADMIN_USERNAME, Username
from loreley_api.common.password_policy import DEFAULT_INITIAL_ADMIN_PASSWORD
from loreley_api.identity.guest_setup import GuestSetup
from loreley_api.identity.passwords import PasswordHasher
from loreley_api.identity.users import new_user_record
from loreley_api.infrastructure.auth_store import (
    AuthStore,
    DocumentConflictError,
    StoredUser,
    StoreUnavailableError,
)

logger = logging.getLogger(__name__)

SETUP_RETRY_INTERVAL_SECONDS = 5.0
CLEANUP_INTERVAL_SECONDS = 600.0
# 停止時に待つ上限。実行中の OpenSearch の呼び出し(タイムアウト 3 秒)が終わる長さ。
STOP_TIMEOUT_SECONDS = 10.0


class SetupState:
    """初期セットアップが済んだか。一度済んだら戻らない。"""

    def __init__(self) -> None:
        self._completed = threading.Event()

    def is_complete(self) -> bool:
        return self._completed.is_set()

    def mark_complete(self) -> None:
        self._completed.set()


class IdentityMaintenance:
    def __init__(
        self,
        *,
        store: AuthStore,
        hasher: PasswordHasher,
        clock: Clock,
        setup_state: SetupState,
        initial_admin_password: str | None,
        is_public: bool,
        retry_interval_seconds: float = SETUP_RETRY_INTERVAL_SECONDS,
        cleanup_interval_seconds: float = CLEANUP_INTERVAL_SECONDS,
    ) -> None:
        self._store = store
        self._hasher = hasher
        self._clock = clock
        self._setup_state = setup_state
        self._initial_password = initial_admin_password or DEFAULT_INITIAL_ADMIN_PASSWORD
        self._is_public = is_public
        self._guest_setup = GuestSetup(store=store, clock=clock)
        self._retry_interval_seconds = retry_interval_seconds
        self._cleanup_interval_seconds = cleanup_interval_seconds
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="identity-maintenance", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=STOP_TIMEOUT_SECONDS)

    def try_complete_setup(self) -> bool:
        """初期セットアップを 1 回試みる。済んだら `True`。例外は送出しない。"""
        try:
            is_ready = self._ensure_initial_users()
        except StoreUnavailableError:
            # 原因は `auth_store` がログに出している。
            return False
        except DocumentConflictError:
            # guest の書き込みが競合した。次の回で読み直してやり直す。
            return False
        except Exception as error:
            # スレッドが黙って終わると、全要求が 503 のままになるので、記録して繰り返す。
            logger.error("initial setup failed: error=%s", type(error).__name__)
            return False
        if is_ready:
            self._setup_state.mark_complete()
        return is_ready

    def delete_expired_credentials(self) -> None:
        """掃除を 1 回行う。失敗は次回に任せる。例外は送出しない。"""
        try:
            self._store.delete_expired_credentials(now=self._clock.now())
        except Exception as error:
            logger.warning("expired credential cleanup failed: error=%s", type(error).__name__)

    def _run(self) -> None:
        while not self.try_complete_setup():
            if self._stopping.wait(self._retry_interval_seconds):
                return
        while not self._stopping.wait(self._cleanup_interval_seconds):
            self.delete_expired_credentials()

    def _ensure_initial_users(self) -> bool:
        # 索引がない間に書くと、マッピングの合わない索引ができうるので、何も書かない。
        missing_indices = self._store.find_missing_indices()
        if missing_indices:
            logger.warning("initial setup is waiting for indices: %s", ", ".join(missing_indices))
            return False
        username = Username(INITIAL_ADMIN_USERNAME)
        admin = self._store.get_user(username)
        # 公開構成の拒否は、guest を含めて何も書く前に確かめる。
        if self._is_public and not self._is_safe_to_publish(admin):
            return False
        guest = self._guest_setup.read_state()
        if admin is None:
            is_new_installation = guest.is_absent or guest.untouched is not None
            if is_new_installation and not self._is_public:
                # guest が索引への最初の書き込みになるよう、`admin` より先に作る。
                self._guest_setup.enable_for_new_installation(guest.untouched)
                self._create_admin(username)
                return True
            if guest.untouched is not None:
                self._guest_setup.advance_version(guest.untouched)
            self._create_admin(username)
        if guest.is_absent:
            self._guest_setup.create_disabled()
        return True

    def _is_safe_to_publish(self, admin: StoredUser | None) -> bool:
        """公開構成で、`admin` が既知のパスワードで使える状態にならないか。"""
        if admin is None:
            if self._initial_password != DEFAULT_INITIAL_ADMIN_PASSWORD:
                return True
            logger.error(
                "initial admin is not created: set LORELEY_INITIAL_ADMIN_PASSWORD to a new "
                "password (12 characters or more) when LORELEY_PUBLIC_ORIGIN is set"
            )
            return False
        still_has_default_password = admin.record.password_change_required and self._hasher.verify(
            admin.record.password_hash, DEFAULT_INITIAL_ADMIN_PASSWORD
        )
        if still_has_default_password:
            logger.error(
                "initial admin still has the default password: change it without "
                "LORELEY_PUBLIC_ORIGIN, or recreate the admin user (see README)"
            )
            return False
        return True

    def _create_admin(self, username: Username) -> None:
        record = new_user_record(
            username,
            password_hash=self._hasher.hash(self._initial_password),
            role=Role.ADMIN,
            source_access=AllSources(),
            now=self._clock.now(),
        )
        try:
            self._store.create_user(record)
        except DocumentConflictError:
            return
        logger.info("initial admin created: username=%s", username)
