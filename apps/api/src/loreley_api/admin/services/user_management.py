"""ユーザー管理(EP-16〜20)。入力の値の検証と、`identity` の呼び出し。

パスワードのハッシュを計算する操作は `password_hash` の枠、ほかは `auth` の枠で呼ぶ。

閲覧範囲の API の形は `source_id` の列挙だけ。保存するときは、サーバーが現在の
`registration_id` を読んで結び付け(クライアントからは受けない)、応答には、いまも一致する
`source_id` だけを載せる。EP-19 は、応答の後でその一致が変わっていれば拒否する(`UserVersion`)。
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from functools import partial

from loreley_api.admin.base.codes import Reason, SourceAccessMode
from loreley_api.admin.base.constants import SOURCE_ID_PATTERN
from loreley_api.admin.base.errors import (
    FieldViolation,
    cannot_modify_guest,
    cannot_modify_self,
    invalid_request,
    unavailable,
    user_not_found,
    username_taken,
    version_conflict,
)
from loreley_api.admin.schemas.users import (
    CreateUserBody,
    SetUserPasswordBody,
    SourceAccessBody,
    UpdateUserBody,
    User,
    UserListResponse,
    UserSourceAccess,
)
from loreley_api.admin.services.user_version import UserVersion
from loreley_api.common.access import (
    MAX_SELECTED_SOURCES,
    AllSources,
    GrantedSourceAccess,
    GrantedSources,
    Role,
    SourceGrant,
)
from loreley_api.common.concurrency import (
    CATEGORY_AUTH,
    CATEGORY_OPENSEARCH,
    CATEGORY_PASSWORD_HASH,
    BlockingRunner,
)
from loreley_api.common.identifiers import Username
from loreley_api.common.password_policy import find_password_violations
from loreley_api.common.results import Failed
from loreley_api.common.timestamps import format_instant
from loreley_api.identity import (
    CannotModifyGuestError,
    CannotModifySelfError,
    GuestRoleNotAllowedError,
    StoreUnavailableError,
    UserAccount,
    UserAdminService,
    UsernameTakenError,
    UserNotFoundError,
    VersionConflictError,
)
from loreley_api.infrastructure.opensearch import SourcesReader


class UserManagementService:
    def __init__(
        self, *, users: UserAdminService, sources: SourcesReader, runner: BlockingRunner
    ) -> None:
        self._users = users
        self._sources = sources
        self._runner = runner

    async def list_users(self) -> UserListResponse:
        accounts = await self._call(CATEGORY_AUTH, self._users.list_users)
        registrations = await self._fetch_granted_registrations(accounts)
        return UserListResponse(items=[_user_of(account, registrations) for account in accounts])

    async def get_user(self, username: Username) -> User:
        account = await self._call(CATEGORY_AUTH, partial(self._users.get_user, username))
        return _user_of(account, await self._fetch_granted_registrations([account]))

    async def create_user(self, body: CreateUserBody) -> User:
        violations: list[FieldViolation] = []
        username = Username.parse(body.username)
        if username is None:
            violations.append(FieldViolation("username", Reason.FORMAT))
        elif username.is_reserved:
            violations.append(FieldViolation("username", Reason.UNSUPPORTED))
        violations += _password_violations(body.password, username=body.username)
        violations += _role_violations(body.role)
        access_violations, registrations = await self._check_source_access(body.source_access)
        violations += access_violations
        # 形の合わないユーザー名は違反を足しているが、型の絞り込みのため条件に含める。
        if violations or username is None:
            raise invalid_request(violations)

        account = await self._call(
            CATEGORY_PASSWORD_HASH,
            partial(
                self._users.create_user,
                username,
                password=body.password,
                role=Role(body.role),
                source_access=_granted_access_of(body.source_access, registrations),
            ),
        )
        # 読み直さない: 作成の後に 503 を返すと、やり直しが `username_taken` になる。
        return _user_of(account, registrations)

    async def update_user(
        self, username: Username, body: UpdateUserBody, *, acting_username: str
    ) -> User:
        violations = _role_violations(body.role)
        access_violations, registrations = await self._check_source_access(body.source_access)
        violations += access_violations
        expected_version = UserVersion.parse(body.version)
        if expected_version is None:
            violations.append(FieldViolation("version", Reason.FORMAT))
        if violations or expected_version is None:
            raise invalid_request(violations)

        # 結び付ける `registration_id`(上で読んだ値)より後に照合する。逆の順にすると、2 つの読み取り
        # の間の登録し直しを見逃し、新しいデータソースに権限が付く。
        await self._require_unchanged_grants(username, expected_version)
        account = await self._call(
            CATEGORY_AUTH,
            partial(
                self._users.update_user,
                username,
                acting_username=acting_username,
                role=Role(body.role),
                enabled=body.enabled,
                source_access=_granted_access_of(body.source_access, registrations),
                expected_version=expected_version.document,
            ),
        )
        return _user_of(account, registrations)

    async def set_password(
        self, username: Username, body: SetUserPasswordBody, *, acting_username: str
    ) -> User:
        violations = _password_violations(body.password, username=username.value)
        if violations:
            raise invalid_request(violations)

        # 応答に要る値は書き込みの前に読む。後で読むと、失敗したときに、パスワードは変わったのに
        # 503 になる。間に権限が足された分は応答に現れず、次の EP-19 が `version_conflict` になる。
        current = await self._call(CATEGORY_AUTH, partial(self._users.get_user, username))
        registrations = await self._fetch_granted_registrations([current])
        account = await self._call(
            CATEGORY_PASSWORD_HASH,
            partial(
                self._users.set_temporary_password,
                username,
                password=body.password,
                acting_username=acting_username,
            ),
        )
        return _user_of(account, registrations)

    async def _require_unchanged_grants(self, username: Username, expected: UserVersion) -> None:
        """`expected` の応答の後で有効な権限が変わっていれば 409。文書の版は更新で照合する。"""
        current = await self._call(CATEGORY_AUTH, partial(self._users.get_user, username))
        registrations = await self._fetch_granted_registrations([current])
        latest = UserVersion.of(current.version, current.source_access, registrations)
        if latest.grants_digest != expected.grants_digest:
            raise version_conflict()

    async def _check_source_access(
        self, access: SourceAccessBody
    ) -> tuple[list[FieldViolation], dict[str, str]]:
        """違反と、指定されたデータソースの現在の `registration_id`。

        違反がなければ、指定された `source_id` はすべて 2 つ目に含まれる。
        """
        violations: list[FieldViolation] = []
        if access.mode not in SourceAccessMode:
            violations.append(FieldViolation("source_access.mode", Reason.UNSUPPORTED))
        registrations: dict[str, str] = {}
        # 件数などの違反があるときは、1 件ずつの検査(データソースの読み取り)をしない。
        if len(access.source_ids) > MAX_SELECTED_SOURCES:
            violations.append(FieldViolation("source_access.source_ids", Reason.RANGE))
        elif access.mode == SourceAccessMode.ALL and access.source_ids:
            violations.append(FieldViolation("source_access.source_ids", Reason.EXCLUSIVE))
        else:
            registrations = await self._fetch_registrations(
                source_id
                for source_id in access.source_ids
                if SOURCE_ID_PATTERN.fullmatch(source_id)
            )
            violations += _source_id_violations(access.source_ids, registrations)
        return violations, registrations

    async def _fetch_granted_registrations(self, accounts: Sequence[UserAccount]) -> dict[str, str]:
        return await self._fetch_registrations(
            grant.source_id
            for account in accounts
            if isinstance(account.source_access, GrantedSources)
            for grant in account.source_access.grants
        )

    async def _fetch_registrations(self, source_ids: Iterable[str]) -> dict[str, str]:
        """存在するデータソースの現在の `registration_id`。読めなければ 503。"""
        unique_ids = sorted(set(source_ids))
        if not unique_ids:
            return {}
        result = await self._runner.run(
            CATEGORY_OPENSEARCH, self._sources.get_registrations, unique_ids
        )
        if isinstance(result, Failed):
            raise unavailable()
        return result.value

    async def _call[T](self, category: str, operation: Callable[[], T]) -> T:
        """`identity` の操作を呼び、失敗を Admin API のエラーにする。"""
        try:
            return await self._runner.run(category, operation)
        except UserNotFoundError:
            raise user_not_found() from None
        except UsernameTakenError:
            raise username_taken() from None
        except VersionConflictError:
            raise version_conflict() from None
        except CannotModifySelfError:
            raise cannot_modify_self() from None
        except CannotModifyGuestError:
            raise cannot_modify_guest() from None
        except GuestRoleNotAllowedError:
            # guest かどうかは利用者を読むまで分からないので、ほかの入力の違反とは別に返す。
            raise invalid_request([FieldViolation("role", Reason.UNSUPPORTED)]) from None
        except StoreUnavailableError:
            raise unavailable() from None


def _source_id_violations(
    source_ids: Sequence[str], registrations: Mapping[str, str]
) -> list[FieldViolation]:
    """形式の違反と、重複・未登録の違反。"""
    violations: list[FieldViolation] = []
    seen_ids: set[str] = set()
    for index, source_id in enumerate(source_ids):
        field = f"source_access.source_ids[{index}]"
        if SOURCE_ID_PATTERN.fullmatch(source_id) is None:
            violations.append(FieldViolation(field, Reason.FORMAT))
        elif source_id in seen_ids or source_id not in registrations:
            violations.append(FieldViolation(field, Reason.UNSUPPORTED))
        seen_ids.add(source_id)
    return violations


def _password_violations(password: str, *, username: str) -> list[FieldViolation]:
    return [
        FieldViolation("password", Reason(violation))
        for violation in find_password_violations(password, username=username)
    ]


def _role_violations(role: str) -> list[FieldViolation]:
    return [] if role in Role else [FieldViolation("role", Reason.UNSUPPORTED)]


def _granted_access_of(
    access: SourceAccessBody, registrations: Mapping[str, str]
) -> GrantedSourceAccess:
    """検証済みの指定を、現在の `registration_id` に結び付けた権限にする。"""
    if access.mode == SourceAccessMode.ALL:
        return AllSources()
    return GrantedSources(
        frozenset(
            SourceGrant(source_id, registrations[source_id]) for source_id in access.source_ids
        )
    )


def _user_of(account: UserAccount, registrations: Mapping[str, str]) -> User:
    match account.source_access:
        case AllSources():
            source_access = UserSourceAccess(mode=SourceAccessMode.ALL, source_ids=[])
        case GrantedSources() as granted:
            source_access = UserSourceAccess(
                mode=SourceAccessMode.SELECTED,
                source_ids=sorted(granted.effective(registrations).source_ids),
            )
    return User(
        username=account.username,
        role=account.role,
        enabled=account.enabled,
        password_change_required=account.password_change_required,
        is_guest=account.is_guest,
        needs_public_approval=account.needs_public_approval,
        source_access=source_access,
        created_at=format_instant(account.created_at),
        updated_at=format_instant(account.updated_at),
        version=str(UserVersion.of(account.version, account.source_access, registrations)),
    )
