"""`identity` の組み立て。`main.py` が 1 回だけ呼ぶ。"""

from dataclasses import dataclass

from loreley_api.common.clock import Clock
from loreley_api.identity.api_tokens import ApiTokenService
from loreley_api.identity.authentication import Authenticator
from loreley_api.identity.delegated_credentials import DelegatedCredentials
from loreley_api.identity.guest import GuestAccess
from loreley_api.identity.maintenance import IdentityMaintenance, SetupState
from loreley_api.identity.passwords import Argon2PasswordHasher, PasswordHasher
from loreley_api.identity.sessions import SessionService
from loreley_api.identity.throttle import LoginThrottle
from loreley_api.identity.users import UserAdminService
from loreley_api.infrastructure.auth_store import AuthStore


@dataclass(frozen=True)
class IdentityServices:
    setup_state: SetupState
    authenticator: Authenticator
    sessions: SessionService
    api_tokens: ApiTokenService
    users: UserAdminService
    maintenance: IdentityMaintenance
    guest_access: GuestAccess
    delegated_credentials: DelegatedCredentials


def build_identity_services(
    *,
    store: AuthStore,
    clock: Clock,
    initial_admin_password: str | None,
    is_public: bool,
    hasher: PasswordHasher | None = None,
) -> IdentityServices:
    """`is_public` は `PUBLIC_ORIGIN` の有無。`hasher` は、テストが差し替える。

    背景の処理は始めないので、呼び出し側が `maintenance.start()`・`stop()` を呼ぶ。
    """
    password_hasher = hasher if hasher is not None else Argon2PasswordHasher()
    setup_state = SetupState()
    return IdentityServices(
        setup_state=setup_state,
        authenticator=Authenticator(store, clock),
        sessions=SessionService(
            store=store, hasher=password_hasher, throttle=LoginThrottle(clock), clock=clock
        ),
        api_tokens=ApiTokenService(store=store, clock=clock),
        users=UserAdminService(
            store=store, hasher=password_hasher, clock=clock, is_public=is_public
        ),
        maintenance=IdentityMaintenance(
            store=store,
            hasher=password_hasher,
            clock=clock,
            setup_state=setup_state,
            initial_admin_password=initial_admin_password,
            is_public=is_public,
        ),
        guest_access=GuestAccess(store=store, is_public=is_public),
        delegated_credentials=DelegatedCredentials(clock),
    )
