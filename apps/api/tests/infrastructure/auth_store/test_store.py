"""`OpenSearchAuthStore`: 呼び出しの内容と、応答・失敗の扱い。生のクライアントは偽物。"""

from datetime import UTC, datetime

import pytest
from opensearchpy.exceptions import (
    ConflictError,
    ConnectionError,
    ConnectionTimeout,
    NotFoundError,
    RequestError,
    TransportError,
)

from loreley_api.common.access import AllSources, Role
from loreley_api.common.identifiers import CredentialId, Username
from loreley_api.infrastructure.auth_store import (
    AuthStoreConfig,
    CredentialKind,
    CredentialRecord,
    DocumentConflictError,
    DocumentVersion,
    GuestSettings,
    InvalidUserDocumentError,
    OpenSearchAuthStore,
    RejectedRequestError,
    StoreUnavailableError,
    UserRecord,
    create_auth_store,
)
from tests.fakes.guests import GUEST, guest_record
from tests.fakes.principals import granted
from tests.log_records import server_side_text

NOW = datetime(2026, 12, 29, 1, 2, 3, 456000, tzinfo=UTC)
TANAKA = Username("tanaka")
CREDENTIAL_ID = CredentialId("a" * 64)


class RecordingClient:
    """呼び出し(API 名と引数)を記録し、API ごとに登録した応答か例外を返す。"""

    def __init__(self, replies: dict[str, object] | None = None, prefix: str = "") -> None:
        self.replies = replies if replies is not None else {}
        self.calls: list[tuple[str, dict[str, object]]] = []
        self._prefix = prefix
        self.is_closed = False

    @property
    def indices(self) -> "RecordingClient":
        namespace = RecordingClient(self.replies, prefix="indices.")
        namespace.calls = self.calls
        return namespace

    def close(self) -> None:
        self.is_closed = True

    def __getattr__(self, name: str):
        api = self._prefix + name

        def call(**arguments: object) -> object:
            self.calls.append((api, arguments))
            reply = self.replies[api]
            if isinstance(reply, Exception):
                raise reply
            return reply(**arguments) if callable(reply) else reply

        return call


def make_store(**replies: object) -> tuple[OpenSearchAuthStore, RecordingClient, RecordingClient]:
    named = {name.replace("__", "."): reply for name, reply in replies.items()}
    read_client, write_client = RecordingClient(named), RecordingClient(named)
    store = OpenSearchAuthStore(
        read_client=read_client,
        write_client=write_client,
        users_index="users",
        sessions_index="sessions",
    )
    return store, read_client, write_client


def user_source(**changes: object) -> dict[str, object]:
    return {
        "username": "tanaka",
        "password_hash": "$argon2id$x",
        "role": "user",
        "enabled": True,
        "password_change_required": False,
        "source_access_mode": "selected",
        "source_grants": [{"source_id": "hr-docs", "registration_id": "r1"}],
        "auth_version": "v1",
        "created_at": "2026-12-29T01:02:03.456Z",
        "updated_at": "2026-12-29T01:02:03.456Z",
        **changes,
    }


def user_record() -> UserRecord:
    return UserRecord(
        username=TANAKA,
        password_hash="$argon2id$x",
        role=Role.USER,
        enabled=True,
        password_change_required=False,
        source_access=granted("hr-docs", registration_id="r1"),
        auth_version="v1",
        created_at=NOW,
        updated_at=NOW,
    )


def found(source: object, **changes: object) -> dict[str, object]:
    return {"found": True, "_source": source, "_seq_no": 12, "_primary_term": 1, **changes}


def session_record(**changes: object) -> CredentialRecord:
    values = {
        "kind": CredentialKind.SESSION,
        "username": TANAKA,
        "auth_version": "v1",
        "created_at": NOW,
        "expires_at": NOW,
        **changes,
    }
    return CredentialRecord(**values)


def search_reply(found_hits: list[object]) -> dict[str, object]:
    return {
        "timed_out": False,
        "_shards": {"failed": 0},
        "hits": {"total": {"value": len(found_hits), "relation": "eq"}, "hits": found_hits},
    }


def not_found(body: dict[str, object]) -> NotFoundError:
    error = body.get("error")
    return NotFoundError(404, error["type"] if error else "", body)


MISSING_INDEX = not_found({"error": {"type": "index_not_found_exception"}, "status": 404})


def test_a_user_is_read_by_id_with_its_version() -> None:
    store, read_client, _ = make_store(get=found(user_source()))

    stored = store.get_user(TANAKA)

    assert stored.record == user_record()
    assert stored.version == DocumentVersion(12, 1)
    assert str(stored.version) == "12.1"
    assert read_client.calls == [("get", {"index": "users", "id": "tanaka"})]


def test_access_to_all_sources_ignores_the_grants() -> None:
    store, _, _ = make_store(get=found(user_source(source_access_mode="all", source_grants=[])))

    assert store.get_user(TANAKA).record.source_access == AllSources()


def test_a_missing_document_is_none() -> None:
    store, _, _ = make_store(get=not_found({"_index": "users", "_id": "tanaka", "found": False}))

    assert store.get_user(TANAKA) is None
    assert store.get_credential(CREDENTIAL_ID) is None


@pytest.mark.parametrize(
    "reply",
    [
        MISSING_INDEX,
        not_found({"status": 404}),
        NotFoundError(404, "not json", None),
        ConnectionError("N/A", "refused", Exception()),
        ConnectionTimeout("TIMEOUT", "timed out", Exception()),
        TransportError(503, "unavailable", {}),
        {"found": False},
        "not an object",
    ],
)
def test_an_unreadable_answer_is_a_failure_and_not_a_missing_document(reply: object) -> None:
    store, _, _ = make_store(get=reply)

    with pytest.raises(StoreUnavailableError) as error_info:
        store.get_user(TANAKA)

    assert error_info.value.__context__ is None


def test_a_missing_index_is_logged_as_an_error(caplog: pytest.LogCaptureFixture) -> None:
    store, _, _ = make_store(get=MISSING_INDEX)

    with pytest.raises(StoreUnavailableError):
        store.get_user(TANAKA)

    [record] = caplog.records
    assert record.levelname == "ERROR"
    assert "auth store index is missing: operation=users.get" in server_side_text(caplog.records)


@pytest.mark.parametrize(
    "changes",
    [
        {"role": "owner"},
        {"enabled": "true"},
        {"password_hash": None},
        {"source_access_mode": "everything"},
        {"source_grants": "hr-docs"},
        {"source_grants": ["hr-docs"]},
        {"source_grants": [{"source_id": "hr-docs"}]},
        {"source_grants": [{"source_id": 1, "registration_id": "r1"}]},
        {"username": "suzuki"},
        {"created_at": "yesterday"},
    ],
)
def test_a_document_of_an_unexpected_shape_is_not_used(changes: dict[str, object]) -> None:
    store, _, _ = make_store(get=found(user_source(**changes)))

    with pytest.raises(StoreUnavailableError):
        store.get_user(TANAKA)


def test_a_user_is_created_only_if_absent_and_refreshed() -> None:
    store, _, write_client = make_store(create={"_seq_no": 0, "_primary_term": 1})

    assert store.create_user(user_record()) == DocumentVersion(0, 1)

    assert write_client.calls == [
        ("create", {"index": "users", "id": "tanaka", "body": user_source(), "refresh": "true"})
    ]


def test_an_update_is_conditional_on_the_version() -> None:
    store, _, write_client = make_store(index={"_seq_no": 13, "_primary_term": 1})

    version = store.update_user(user_record(), expected_version=DocumentVersion(12, 1))

    assert version == DocumentVersion(13, 1)
    [(api, arguments)] = write_client.calls
    assert api == "index"
    assert (arguments["if_seq_no"], arguments["if_primary_term"]) == (12, 1)
    assert arguments["refresh"] == "true"


def test_a_conflict_is_told_apart_from_a_failure() -> None:
    conflict = ConflictError(409, "version_conflict_engine_exception", {})
    store, _, _ = make_store(create=conflict, index=conflict)

    with pytest.raises(DocumentConflictError):
        store.create_user(user_record())
    with pytest.raises(DocumentConflictError):
        store.update_user(user_record(), expected_version=DocumentVersion(1, 1))


def test_a_rejected_request_is_logged_as_an_error_without_the_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    rejected = RequestError(400, "strict_dynamic_mapping_exception", {"secret": "SENTINEL"})
    store, _, _ = make_store(create=rejected)

    with pytest.raises(StoreUnavailableError):
        store.create_user(user_record())

    text = server_side_text(caplog.records)
    assert "error_type=strict_dynamic_mapping_exception" in text
    assert "SENTINEL" not in text and "argon2" not in text


def test_the_users_are_listed_with_versions_in_name_order() -> None:
    store, read_client, _ = make_store(search=search_reply([found(user_source(), _id="tanaka")]))

    [stored] = store.list_users()

    assert stored.record == user_record()
    [(_, arguments)] = read_client.calls
    assert arguments["index"] == "users"
    assert arguments["body"]["sort"] == [{"username": "asc"}]
    assert arguments["body"]["size"] == 10_000
    assert arguments["body"]["seq_no_primary_term"] is True


@pytest.mark.parametrize(
    "changes",
    [
        {"timed_out": True},
        {"_shards": {"failed": 1}},
        {"hits": {"total": {"value": 10_001, "relation": "eq"}, "hits": []}},
        {"hits": {"total": {"value": 10_000, "relation": "gte"}, "hits": []}},
    ],
)
def test_a_partial_list_is_a_failure(changes: dict[str, object]) -> None:
    store, _, _ = make_store(search={**search_reply([]), **changes})

    with pytest.raises(StoreUnavailableError):
        store.list_users()


def test_only_valid_api_tokens_of_the_user_are_searched() -> None:
    source = {
        "kind": "api_token",
        "username": "tanaka",
        "auth_version": "v1",
        "created_at": "2026-12-29T01:02:03.456Z",
        "expires_at": "2026-12-29T01:02:03.456Z",
        "token_id": "id-1",
        "name": "cli",
    }
    store, read_client, _ = make_store(search=search_reply([{"_id": "a" * 64, "_source": source}]))

    [token] = store.list_api_tokens(TANAKA, auth_version="v1", now=NOW)

    assert token.credential_id == CREDENTIAL_ID
    assert token.record == session_record(
        kind=CredentialKind.API_TOKEN, token_id="id-1", name="cli"
    )
    [(_, arguments)] = read_client.calls
    assert arguments["index"] == "sessions"
    assert arguments["body"]["query"]["bool"]["filter"] == [
        {"term": {"kind": "api_token"}},
        {"term": {"username": "tanaka"}},
        {"term": {"auth_version": "v1"}},
        {"range": {"expires_at": {"gt": "2026-12-29T01:02:03.456Z"}}},
    ]


@pytest.mark.parametrize(
    ("kind", "refresh"),
    [(CredentialKind.SESSION, "false"), (CredentialKind.API_TOKEN, "true")],
)
def test_only_api_tokens_are_refreshed(kind: CredentialKind, refresh: str) -> None:
    store, _, write_client = make_store(create={}, delete={})
    record = session_record(kind=kind, token_id="id-1", name="cli")

    store.create_credential(CREDENTIAL_ID, record)
    store.delete_credential(CREDENTIAL_ID, kind=kind)

    assert [arguments["refresh"] for _, arguments in write_client.calls] == [refresh, refresh]
    stored_fields = set(write_client.calls[0][1]["body"])
    assert ("token_id" in stored_fields) is (kind is CredentialKind.API_TOKEN)


def test_a_credential_round_trips() -> None:
    documents: dict[str, object] = {}

    def create(*, index: str, id: str, body: dict, refresh: str) -> object:
        documents[id] = body
        return {}

    store, _, _ = make_store(create=create, get=lambda **_: found(documents["a" * 64]))

    store.create_credential(CREDENTIAL_ID, session_record())

    assert store.get_credential(CREDENTIAL_ID) == session_record()


def test_deleting_a_missing_credential_is_not_a_failure() -> None:
    store, _, _ = make_store(delete=not_found({"result": "not_found"}))

    store.delete_credential(CREDENTIAL_ID, kind=CredentialKind.SESSION)


def test_deleting_without_the_index_is_a_failure() -> None:
    store, _, _ = make_store(delete=MISSING_INDEX)

    with pytest.raises(StoreUnavailableError):
        store.delete_credential(CREDENTIAL_ID, kind=CredentialKind.SESSION)


def test_expired_credentials_are_deleted_by_query() -> None:
    store, _, write_client = make_store(delete_by_query={"timed_out": False, "failures": []})

    store.delete_expired_credentials(now=NOW)

    assert write_client.calls == [
        (
            "delete_by_query",
            {
                "index": "sessions",
                "body": {"query": {"range": {"expires_at": {"lte": "2026-12-29T01:02:03.456Z"}}}},
                "conflicts": "proceed",
            },
        )
    ]


def test_an_incomplete_cleanup_is_a_failure() -> None:
    store, _, _ = make_store(delete_by_query={"timed_out": False, "failures": [{}]})

    with pytest.raises(StoreUnavailableError):
        store.delete_expired_credentials(now=NOW)


def test_the_missing_indices_are_reported() -> None:
    store, _, _ = make_store(indices__exists=lambda *, index: index == "users")

    assert store.find_missing_indices() == ("sessions",)


def test_the_two_clients_differ_only_in_retries_and_close_together() -> None:
    config = AuthStoreConfig(
        url="http://opensearch.invalid:9200",
        username="writer",
        password="secret",
        verify_certs=True,
        users_index="users",
        sessions_index="sessions",
    )

    store = create_auth_store(config, ca_certs=None)

    transports = [store._read_client.transport, store._write_client.transport]
    assert [transport.max_retries for transport in transports] == [1, 0]
    assert [transport.retry_on_timeout for transport in transports] == [False, False]
    store.close()
    assert "secret" not in repr(config)


def test_closing_closes_both_clients() -> None:
    store, read_client, write_client = make_store()

    store.close()

    assert read_client.is_closed and write_client.is_closed


# --- 組み込みの guest の文書 ---


def guest_source(**changes: object) -> dict[str, object]:
    return user_source(
        **{
            "username": "guest",
            "password_hash": "!",
            "builtin": "guest",
            "guest_public_allowed": False,
            **changes,
        }
    )


def test_the_guest_fields_are_written_only_to_the_guest() -> None:
    store, _, write_client = make_store(create={"_seq_no": 0, "_primary_term": 1})

    store.create_user(user_record())
    store.create_user(guest_record(public_allowed=True))

    user_body, guest_body = (arguments["body"] for _, arguments in write_client.calls)
    assert {"builtin", "guest_public_allowed"}.isdisjoint(user_body)
    assert (guest_body["builtin"], guest_body["guest_public_allowed"]) == ("guest", True)
    assert guest_body["password_hash"] == "!"


def test_the_guest_document_is_read_as_the_built_in_guest() -> None:
    store, _, _ = make_store(get=found(guest_source(guest_public_allowed=True)))

    record = store.get_user(GUEST).record

    assert record.is_guest
    assert record.guest == GuestSettings(public_allowed=True)


@pytest.mark.parametrize(
    "source",
    [
        user_source(username="guest"),
        user_source(username="guest", guest_public_allowed=True),
    ],
    ids=["no-mark", "without-the-mark-only"],
)
def test_a_document_without_the_mark_is_an_ordinary_user(source: dict[str, object]) -> None:
    store, _, _ = make_store(get=found(source))

    record = store.get_user(GUEST).record

    assert not record.is_guest
    assert record.password_hash == "$argon2id$x"


BROKEN_GUEST_CHANGES = [
    {"builtin": "admin"},
    {"builtin": None},
    {"guest_public_allowed": None},
    {"guest_public_allowed": "true"},
    {"password_hash": "$argon2id$x"},
    {"role": "admin"},
    {"password_change_required": True},
    {"username": "tanaka"},
    {"enabled": "true"},
    {"source_grants": None},
]


@pytest.mark.parametrize("changes", BROKEN_GUEST_CHANGES)
def test_a_broken_guest_document_is_told_apart_from_a_failure(
    changes: dict[str, object], caplog: pytest.LogCaptureFixture
) -> None:
    store, _, _ = make_store(get=found(guest_source(**changes)))

    with pytest.raises(InvalidUserDocumentError):
        store.get_user(GUEST)

    assert [record.levelname for record in caplog.records] == ["ERROR"]


def test_the_built_in_mark_of_another_name_is_invalid() -> None:
    store, _, _ = make_store(get=found(guest_source(username="tanaka")))

    with pytest.raises(InvalidUserDocumentError):
        store.get_user(TANAKA)


@pytest.mark.parametrize(
    "reply",
    [
        MISSING_INDEX,
        ConnectionError("N/A", "refused", Exception()),
        {"found": True, "_source": guest_source()},
    ],
    ids=["missing-index", "unreachable", "no-version"],
)
def test_a_failure_to_read_the_guest_is_not_a_broken_document(reply: object) -> None:
    store, _, _ = make_store(get=reply)

    with pytest.raises(StoreUnavailableError) as error_info:
        store.get_user(GUEST)

    assert not isinstance(error_info.value, InvalidUserDocumentError)


def test_a_rejected_write_is_told_apart_from_a_failure() -> None:
    rejected = RequestError(400, "strict_dynamic_mapping_exception", {})
    unreachable = ConnectionError("N/A", "refused", Exception())
    store, _, _ = make_store(create=rejected, index=unreachable)

    with pytest.raises(RejectedRequestError):
        store.create_user(guest_record())
    with pytest.raises(StoreUnavailableError) as error_info:
        store.update_user(guest_record(), expected_version=DocumentVersion(1, 1))
    assert not isinstance(error_info.value, RejectedRequestError)


def test_the_list_leaves_out_only_a_broken_guest(caplog: pytest.LogCaptureFixture) -> None:
    hits = [
        found(guest_source(role="admin"), _id="guest"),
        found(user_source(), _id="tanaka"),
    ]
    store, _, _ = make_store(search=search_reply(hits))

    assert [user.record for user in store.list_users()] == [user_record()]
    assert [record.levelname for record in caplog.records] == ["ERROR"]


def test_a_broken_document_of_another_user_fails_the_list() -> None:
    hits = [found(guest_source(), _id="guest"), found(user_source(role="x"), _id="tanaka")]
    store, _, _ = make_store(search=search_reply(hits))

    with pytest.raises(StoreUnavailableError):
        store.list_users()
