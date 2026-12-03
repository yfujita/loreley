"""`OpenSearchRequestRelay`(EP-15 の中継の層)を、ローカル HTTP スタブで確かめる(C 3.8・11章 17)。

実 HTTP のため、受けたメソッド・生のパス・本文・ヘッダー・接続の数が確かめられる。読み取り専用の
保証のうち、実行時の検査(メソッドは GET・HEAD、パスの不変条件)は、**偽の OpenSearch に何も届かない**
ことで確かめる(AST の検査は `tests/architecture/test_read_only_rules.py`)。
"""

import base64
import io
import logging
import time
from collections.abc import Iterator
from dataclasses import replace

import pytest
import urllib3

from loreley_api.common.logging_setup import configure_logging
from loreley_api.infrastructure.opensearch import (
    OpenSearchConnectionConfig,
    OpenSearchRequestRelay,
    RelayedResponse,
    RelayGuardViolationError,
    RelayUnavailableError,
)
from loreley_api.infrastructure.opensearch.request_relay import RELAY_RESPONSE_MAX_BYTES
from tests.api_config import SENTINEL_PASSWORD, make_api_config
from tests.fakes.local_http_server import (
    LocalHttpServer,
    StubReply,
    closed_port,
    local_http_server,
)
from tests.secret_assertions import assert_secret_absent
from tests.timing import TIMING_SLACK_SECONDS

TIMEOUT_SECONDS = 0.4
# 待たされた要求が、中継の層自身のタイムアウトで戻ることの確認に使う、スタブの遅延。
LONG_DELAY_SECONDS = 5.0
JSON_CONTENT_TYPE = "application/json; charset=UTF-8"
SENTINEL_PATH = "SENTINEL-PATH-SEGMENT"
SENTINEL_BODY = "SENTINEL-BODY-VALUE"


class RecordsCollector(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


def make_config(url: str, **overrides: object) -> OpenSearchConnectionConfig:
    """認証なし・短いタイムアウトの接続設定(`overrides` で上書きする)。"""
    config = replace(
        make_api_config().opensearch,
        url=url,
        username=None,
        password=None,
        request_timeout_seconds=TIMEOUT_SECONDS,
    )
    return replace(config, **overrides)


@pytest.fixture
def server() -> Iterator[LocalHttpServer]:
    with local_http_server() as stub:
        yield stub


@pytest.fixture
def relay(server: LocalHttpServer) -> Iterator[OpenSearchRequestRelay]:
    created = OpenSearchRequestRelay(make_config(server.url), ca_certs=None)
    yield created
    created.close()


# --- メソッド・パス・本文 ---


def test_get_is_sent_as_a_get_and_head_as_a_head(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    relay.get("/", None)
    relay.head("/index-a")

    assert [(request.method, request.path) for request in server.requests] == [
        ("GET", "/"),
        ("HEAD", "/index-a"),
    ]


@pytest.mark.parametrize(
    "path", ["/", "/_cat/indices?v", "/_search?q=a:b", "/_msearch", "/index-a/_doc/1?pretty=true"]
)
def test_the_path_and_the_query_are_sent_as_given(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, path: str
) -> None:
    relay.get(path, None)

    assert [request.path for request in server.requests] == [path]


@pytest.mark.parametrize("base_suffix", ["", "/"])
def test_the_path_is_appended_to_the_configured_url_without_a_double_slash(
    server: LocalHttpServer, base_suffix: str
) -> None:
    relay = OpenSearchRequestRelay(make_config(server.url + base_suffix), ca_certs=None)

    relay.get("/_cluster/health", None)
    relay.close()

    # `request.path` は、http.server が先頭の `//` を直してしまう。生のリクエスト行で確かめる。
    assert [request.request_line for request in server.requests] == [
        "GET /_cluster/health HTTP/1.1"
    ]


@pytest.mark.parametrize(
    ("suffix", "request_line"),
    [
        ("?x=1", "GET /_cat/indices HTTP/1.1"),
        ("/?x=1", "GET /_cat/indices HTTP/1.1"),
        ("#fragment", "GET /_cat/indices HTTP/1.1"),
        ("/prefix?x=1#fragment", "GET /prefix/_cat/indices HTTP/1.1"),
    ],
)
def test_the_query_and_the_fragment_of_the_configured_url_are_not_used(
    server: LocalHttpServer, suffix: str, request_line: str
) -> None:
    """設定の URL にクエリがあっても、後ろへ連結したパスの途中に入らない(`/?x=1/_cat/...`)。"""
    relay = OpenSearchRequestRelay(make_config(server.url + suffix), ca_certs=None)

    relay.get("/_cat/indices", None)
    relay.close()

    assert [request.request_line for request in server.requests] == [request_line]


def test_a_body_is_sent_with_a_json_content_type(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    body = '{"query": {"match_all": {}}}'

    relay.get("/index-a/_search", body)

    [request] = server.requests
    assert request.body == body.encode()
    assert request.headers["content-type"] == "application/json"


def test_a_ndjson_body_is_sent_as_it_is(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    body = '{"index": "a"}\n{"query": {"match_all": {}}}\n'

    relay.get("/_msearch", body)

    assert server.requests[0].body == body.encode()


def test_a_non_ascii_body_is_sent_as_utf_8(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    relay.get("/_search", '{"q": "検索語"}')

    assert server.requests[0].body == '{"q": "検索語"}'.encode()


def test_a_lone_surrogate_in_the_body_is_replaced_instead_of_failing(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    """JSON の `\\ud800`(孤立サロゲート)は UTF-8 にできない。想定外の例外にしない。"""
    relay.get("/_search", '{"q": "a\ud800b"}')

    assert server.requests[0].body == b'{"q": "a?b"}'


@pytest.mark.parametrize("body", [None, ""])
def test_no_body_means_no_content_type_and_no_body(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, body: str | None
) -> None:
    relay.get("/_cluster/health", body)

    [request] = server.requests
    assert request.body == b""
    assert "content-type" not in request.headers
    assert request.headers.get("content-length", "0") == "0"


def test_head_has_no_body_and_no_content_type(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    relay.head("/index-a")

    [request] = server.requests
    assert request.body == b""
    assert "content-type" not in request.headers


def test_the_response_is_not_asked_to_be_compressed(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    """上限を実際のバイト数で測るため(`Accept-Encoding` を付けない。http.client は `identity`)。"""
    relay.get("/", None)

    assert server.requests[0].headers.get("accept-encoding", "identity") == "identity"


@pytest.mark.parametrize(
    ("path", "received_path"),
    [
        ("/a b", "/a%20b"),
        ("/a#fragment", "/a"),
        ("/a/../b", "/b"),
        ("/%E3%81%82?q=%E3%81%82", "/%E3%81%82?q=%E3%81%82"),
        ("/あ", "/%E3%81%82"),
    ],
)
def test_the_special_characters_of_the_path_are_normalized_by_urllib3(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, path: str, received_path: str
) -> None:
    """検証は先頭の `/`・`//`・制御文字だけで、他の文字の扱いは送信時の挙動に従う(AAPI-U-15)。

    urllib3 2.8.0 の実測: 空白は `%20`、`#` 以降(フラグメント)は送らない、ドットセグメントは除去、
    非 ASCII は UTF-8 の `%` エンコード。
    """
    relay.get(path, None)

    assert [request.path for request in server.requests] == [received_path]


# --- 応答 ---


def test_the_status_content_type_and_body_of_the_response_are_returned(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(
        StubReply(200, b'{"name": "node-1"}', headers={"Content-Type": JSON_CONTENT_TYPE})
    )

    response = relay.get("/", None)

    assert response == RelayedResponse(
        status=200, content_type=JSON_CONTENT_TYPE, body='{"name": "node-1"}', truncated=False
    )


@pytest.mark.parametrize("status", [400, 404, 409, 429, 500, 503])
def test_a_4xx_or_5xx_response_is_returned_as_it_is_and_not_retried(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, status: int
) -> None:
    error_body = '{"error": {"type": "index_not_found_exception"}, "status": 404}'
    server.set_default_reply(
        StubReply(status, error_body.encode(), headers={"Content-Type": JSON_CONTENT_TYPE})
    )

    response = relay.get("/no-such-index/_search", None)

    assert (response.status, response.body) == (status, error_body)
    assert len(server.requests) == 1  # 再試行しない


def test_a_cat_text_response_is_returned_as_text(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    table = "health status index\ngreen  open   loreley-documents-000001\n"
    server.set_default_reply(
        StubReply(200, table.encode(), headers={"Content-Type": "text/plain; charset=UTF-8"})
    )

    response = relay.get("/_cat/indices?v", None)

    assert response.content_type == "text/plain; charset=UTF-8"
    assert response.body == table


def test_a_response_without_a_content_type_has_none(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"x"))

    assert relay.get("/", None).content_type is None


def test_head_returns_the_status_and_headers_with_an_empty_body(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(
        StubReply(200, b"not sent", headers={"Content-Type": JSON_CONTENT_TYPE})
    )

    response = relay.head("/index-a")

    assert response == RelayedResponse(
        status=200, content_type=JSON_CONTENT_TYPE, body="", truncated=False
    )


def test_head_of_a_missing_index_is_a_404_not_a_failure(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(404, b"not sent"))

    response = relay.head("/no-such-index")

    assert (response.status, response.body) == (404, "")


def test_invalid_utf_8_bytes_in_the_response_are_replaced(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"a\xffb"))

    assert relay.get("/", None).body == "a�b"


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_a_redirect_is_not_followed_and_is_returned_as_the_status(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, status: int
) -> None:
    """リダイレクト先は OpenSearch 以外になりうる(SSRF の予防)。"""
    with local_http_server() as redirect_target:
        server.set_default_reply(StubReply(status, headers={"Location": redirect_target.url}))

        response = relay.get("/", None)

        assert response.status == status
        assert len(server.requests) == 1
        assert redirect_target.requests == []
        assert redirect_target.connection_count == 0


# --- 応答本文の上限 ---


def test_a_body_of_exactly_the_limit_is_not_truncated(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"a" * RELAY_RESPONSE_MAX_BYTES))

    response = relay.get("/", None)

    assert len(response.body) == RELAY_RESPONSE_MAX_BYTES
    assert response.truncated is False


def test_a_body_one_byte_over_the_limit_is_cut_at_the_limit_and_truncated(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"a" * (RELAY_RESPONSE_MAX_BYTES + 1)))

    response = relay.get("/", None)

    assert response.body == "a" * RELAY_RESPONSE_MAX_BYTES
    assert response.truncated is True


def test_a_body_much_larger_than_the_limit_is_cut_at_the_limit(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"a" * (RELAY_RESPONSE_MAX_BYTES * 3)))

    response = relay.get("/", None)

    assert len(response.body) == RELAY_RESPONSE_MAX_BYTES
    assert response.truncated is True


def test_a_multibyte_character_ending_exactly_at_the_limit_is_kept(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    body = "a" * (RELAY_RESPONSE_MAX_BYTES - 3) + "あ"
    server.set_default_reply(StubReply(200, body.encode()))

    response = relay.get("/", None)

    assert response.body == body
    assert response.truncated is False


def test_a_multibyte_character_cut_by_the_limit_becomes_a_replacement_character(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    body = "a" * (RELAY_RESPONSE_MAX_BYTES - 1) + "あ"  # 上限の 1 バイト目が「あ」の先頭
    server.set_default_reply(StubReply(200, body.encode()))

    response = relay.get("/", None)

    assert response.body == "a" * (RELAY_RESPONSE_MAX_BYTES - 1) + "�"
    assert response.truncated is True


def test_head_does_not_read_the_body_even_if_a_length_is_declared(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"a" * (RELAY_RESPONSE_MAX_BYTES + 1)))

    response = relay.head("/index-a")

    assert (response.body, response.truncated) == ("", False)


# --- 接続の扱い(読み残しのある接続を使い回さない。AAA-U-15) ---


def test_a_fully_read_response_leaves_the_connection_reusable(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"{}", keep_alive=True))

    relay.get("/", None)
    relay.get("/", None)

    assert server.connection_count == 1


def test_a_truncated_response_closes_the_connection_instead_of_reusing_it(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    # 上限を大きく超える本文(読み残しが残る)。上限+1 バイトちょうどなら、読み切るので残らない。
    server.set_default_reply(StubReply(200, b"a" * (RELAY_RESPONSE_MAX_BYTES * 2), keep_alive=True))
    first = relay.get("/", None)
    assert first.truncated is True

    server.set_default_reply(StubReply(200, b"{}", keep_alive=True))
    second = relay.get("/", None)

    assert (second.status, second.body) == (200, "{}")
    assert server.connection_count == 2  # 読み残しのある接続を使い回さず、新しい接続で送った


def test_a_head_response_does_not_break_the_next_request(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    """HEAD の応答を読まずに接続をプールへ戻すと、次の要求が `ResponseNotReady` で失敗する。"""
    server.set_default_reply(StubReply(200, b"{}", keep_alive=True))

    for _ in range(3):
        assert relay.head("/index-a").status == 200
        assert relay.get("/", None).status == 200


class ResponseEvents:
    """urllib3 の応答の `close`・`release_conn` の呼び出しの記録(応答ごと。作られた順)。

    CPython は、参照の消えた応答を(別のテストのものも)終了処理で `close` する。その呼び出しを
    混ぜないよう、このテストの間に作られた応答だけを記録し、応答への参照を持ち続ける(終了処理で
    閉じられない)。
    """

    def __init__(self) -> None:
        self._responses: list[urllib3.response.HTTPResponse] = []
        self._events: list[tuple[int, str]] = []

    def created(self, response: urllib3.response.HTTPResponse) -> None:
        self._responses.append(response)

    def called(self, response: urllib3.response.HTTPResponse, name: str) -> None:
        for index, known in enumerate(self._responses):
            if known is response:
                self._events.append((index, name))

    def of_response(self, index: int) -> list[str]:
        return [name for event_index, name in self._events if event_index == index]

    @property
    def response_count(self) -> int:
        return len(self._responses)


@pytest.fixture
def response_events(monkeypatch: pytest.MonkeyPatch) -> ResponseEvents:
    events = ResponseEvents()
    response_class = urllib3.response.HTTPResponse
    original_init = response_class.__init__

    def recording_init(
        self: urllib3.response.HTTPResponse, *args: object, **kwargs: object
    ) -> None:
        original_init(self, *args, **kwargs)  # type: ignore[arg-type]
        events.created(self)

    monkeypatch.setattr(response_class, "__init__", recording_init)

    def record(name: str) -> None:
        original = getattr(response_class, name)

        def recording(self: urllib3.response.HTTPResponse) -> None:
            events.called(self, name)
            original(self)

        monkeypatch.setattr(response_class, name, recording)

    record("close")
    record("release_conn")
    return events


def test_an_unread_response_is_closed_before_the_connection_goes_back_to_the_pool(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, response_events: ResponseEvents
) -> None:
    """CPython は応答の参照が消えたときに閉じる(IOBase の終了処理)が、それに頼らず、返す前に閉じる。

    読み残しのある接続(上限で切った GET、本文を読まない HEAD)が、プールの中で応答が開いたままに
    ならないようにする(開いたままだと、次の要求が `ResponseNotReady` で失敗する)。
    """
    server.set_default_reply(StubReply(200, b"a" * (RELAY_RESPONSE_MAX_BYTES * 2), keep_alive=True))

    relay.get("/", None)
    relay.head("/")

    assert response_events.response_count == 2
    assert response_events.of_response(0)[:2] == ["close", "release_conn"]
    assert response_events.of_response(1)[:2] == ["close", "release_conn"]


def test_a_fully_read_response_is_released_without_being_closed_first(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, response_events: ResponseEvents
) -> None:
    server.set_default_reply(StubReply(200, b"{}", keep_alive=True))

    relay.get("/", None)

    assert response_events.of_response(0)[0] == "release_conn"


# --- チャンク転送の応答(`Content-Length` がない。AAA-U-15) ---


def test_a_chunked_response_over_the_limit_is_cut_and_the_connection_is_not_reused(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    body = b"a" * (RELAY_RESPONSE_MAX_BYTES * 2)
    server.set_default_reply(StubReply(200, body, keep_alive=True, chunked=True))

    first = relay.get("/", None)
    server.set_default_reply(StubReply(200, b"{}", keep_alive=True, chunked=True))
    second = relay.get("/", None)

    assert (len(first.body), first.truncated) == (RELAY_RESPONSE_MAX_BYTES, True)
    assert (second.status, second.body, second.truncated) == (200, "{}", False)
    assert server.connection_count == 2  # 読み残しのあるチャンク転送の接続を、使い回さない


def test_a_chunked_response_within_the_limit_is_read_in_full_and_the_connection_is_reused(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    body = "a" * (RELAY_RESPONSE_MAX_BYTES - 1) + "b"  # 上限ちょうど(複数のチャンクに分かれる)
    server.set_default_reply(StubReply(200, body.encode(), keep_alive=True, chunked=True))

    responses = [relay.get("/", None), relay.get("/", None)]

    assert [(response.body, response.truncated) for response in responses] == [(body, False)] * 2
    assert server.connection_count == 1


def test_a_chunked_response_one_byte_over_the_limit_is_truncated(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(
        StubReply(200, b"a" * (RELAY_RESPONSE_MAX_BYTES + 1), keep_alive=True, chunked=True)
    )

    response = relay.get("/", None)

    assert (len(response.body), response.truncated) == (RELAY_RESPONSE_MAX_BYTES, True)


# --- 通信の失敗 ---


def test_a_refused_connection_is_an_unavailable_error() -> None:
    relay = OpenSearchRequestRelay(make_config(f"http://127.0.0.1:{closed_port()}"), ca_certs=None)

    with pytest.raises(RelayUnavailableError):
        relay.get("/", None)
    with pytest.raises(RelayUnavailableError):
        relay.head("/")
    relay.close()


def test_no_response_within_the_timeout_is_an_unavailable_error_and_returns_in_time(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, delay_seconds=LONG_DELAY_SECONDS))

    started_at = time.monotonic()
    with pytest.raises(RelayUnavailableError):
        relay.get("/", None)
    elapsed_seconds = time.monotonic() - started_at

    assert elapsed_seconds < TIMEOUT_SECONDS + TIMING_SLACK_SECONDS
    assert len(server.requests) == 1  # 再試行しない


def test_a_connection_closed_without_a_response_is_an_unavailable_error_and_not_retried(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(mode="drop"))

    with pytest.raises(RelayUnavailableError):
        relay.get("/", None)

    assert len(server.requests) == 1


def test_a_body_cut_off_while_it_is_being_read_is_an_unavailable_error(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    server.set_default_reply(StubReply(200, b"partial", mode="truncate"))

    with pytest.raises(RelayUnavailableError):
        relay.get("/", None)


def test_the_unavailable_error_carries_no_url_or_message_from_the_cause() -> None:
    relay = OpenSearchRequestRelay(make_config(f"http://127.0.0.1:{closed_port()}"), ca_certs=None)

    with pytest.raises(RelayUnavailableError) as raised:
        relay.get(f"/{SENTINEL_PATH}", None)
    relay.close()

    error = raised.value
    assert str(error) == ""
    assert error.__cause__ is None
    assert error.__suppress_context__  # 元の例外(URL を含みうる)を連鎖に残さない


# --- 実行時の検査: GET・HEAD 以外・条件に反するパスは、送らずに失敗する(C 2.3 (6)) ---


@pytest.mark.parametrize(
    "method", ["POST", "PUT", "DELETE", "PATCH", "OPTIONS", "get", "Get", "head", "", "GET "]
)
def test_a_method_other_than_get_or_head_is_not_sent_and_fails(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, method: str
) -> None:
    with pytest.raises(RelayGuardViolationError) as raised:
        relay._send_once(method, "/index-a", '{"a": 1}')

    assert raised.value.reason == "method"
    assert server.requests == []
    assert server.connection_count == 0


@pytest.mark.parametrize(
    "path",
    [
        "",
        "index-a",
        "@evil.example/",
        "@127.0.0.1:9/",
        "//evil.example/x",
        "//",
        "http://evil.example/",
        " /x",
        "/a\nb",
        "/a\rb",
        "/a\tb",
        "/a\x00b",
        "/a\x1fb",
        "/a\x7fb",
        "\n/x",
        "/x\n",
    ],
)
def test_a_path_that_breaks_the_invariant_is_not_sent_and_fails(
    server: LocalHttpServer, relay: OpenSearchRequestRelay, path: str
) -> None:
    with pytest.raises(RelayGuardViolationError) as raised_get:
        relay.get(path, None)
    with pytest.raises(RelayGuardViolationError) as raised_head:
        relay.head(path)

    assert (raised_get.value.reason, raised_head.value.reason) == ("path", "path")
    assert server.requests == []
    assert server.connection_count == 0


def test_a_userinfo_style_path_would_reach_another_host_without_the_guard() -> None:
    """ガードの必要性の確認: `@host` 形式のパスを URL に連結すると、送り先のホストが変わる。

    素の urllib3 では別のホストに届くことを示し(対照)、中継の層は送らないことを確かめる。
    """
    with local_http_server() as opensearch, local_http_server() as other:
        other_host = other.url.removeprefix("http://")
        hijacking_path = f"@{other_host}/_search"
        pool = urllib3.PoolManager()
        try:
            pool.request("GET", opensearch.url + hijacking_path, retries=False)
        finally:
            pool.clear()
        assert len(other.requests) == 1  # 対照: ガードがなければ other に届く
        other_requests_before = len(other.requests)

        relay = OpenSearchRequestRelay(make_config(opensearch.url), ca_certs=None)
        with pytest.raises(RelayGuardViolationError):
            relay.get(hijacking_path, None)
        relay.close()

        assert len(other.requests) == other_requests_before
        assert opensearch.requests == []


@pytest.mark.parametrize(
    "path_template",
    [
        r"/\@{other}/x",
        r"/\\{other}/x",
        "/@{other}/x",
        "/%40{other}/x",
        r"/\{other}",
    ],
    ids=[
        "slash-backslash-at",
        "slash-two-backslashes",
        "slash-at",
        "slash-encoded-at",
        "backslash",
    ],
)
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_path_starting_with_a_slash_never_reaches_a_host_other_than_the_configured_one(
    path_template: str, method: str
) -> None:
    """`/` で始まるパスは、バックスラッシュや `@` を含んでも、送り先のホストを変えられない。"""
    with local_http_server() as opensearch, local_http_server() as other:
        path = path_template.format(other=other.url.removeprefix("http://"))
        relay = OpenSearchRequestRelay(make_config(opensearch.url), ca_certs=None)

        response = relay.get(path, None) if method == "GET" else relay.head(path)
        relay.close()

        assert response.status == 200
        assert [request.method for request in opensearch.requests] == [method]
        assert other.requests == []
        assert other.connection_count == 0


@pytest.mark.parametrize(
    ("path", "request_line"),
    [
        ("/a/../b", "GET /prefix/b HTTP/1.1"),
        ("/../../x", "GET /x HTTP/1.1"),
        ("/a#fragment", "GET /prefix/a HTTP/1.1"),
    ],
)
def test_dot_segments_can_leave_the_path_prefix_of_the_configured_url(
    server: LocalHttpServer, path: str, request_line: str
) -> None:
    """ユーザー判断(2026-12-03)で受け入れた現状の仕様: 設定の URL にパスのプレフィックスがあると、
    `..` でそのプレフィックスの外へ出られる(送り先のホストは変わらない)。

    urllib3 が、送信の前にドットセグメントを取り除き、`#` 以降(フラグメント)を捨てるため。
    OpenSearch の前にプレフィックスで振り分けるプロキシを置く構成では、EP-15 で、同じホストの
    他のパスに届きうる。設計書に明記してある。
    """
    relay = OpenSearchRequestRelay(make_config(server.url + "/prefix"), ca_certs=None)

    relay.get(path, None)
    relay.close()

    assert [request.request_line for request in server.requests] == [request_line]


def test_a_guard_violation_is_not_an_unavailable_error() -> None:
    """呼び出しの不具合は、一時的な障害(503)に見える `RelayUnavailableError` にしない。"""
    assert not issubclass(RelayGuardViolationError, RelayUnavailableError)
    assert not issubclass(RelayUnavailableError, RelayGuardViolationError)


# --- 認証 ---


def test_basic_authentication_is_sent_when_configured(server: LocalHttpServer) -> None:
    config = make_config(server.url, username="user", password="pass:word-é")
    relay = OpenSearchRequestRelay(config, ca_certs=None)

    relay.get("/", None)
    relay.head("/")
    relay.close()

    # opensearch-py(読み取り用クライアント)と同じ、Latin-1 のバイト列(UTF-8 の `é` は 2 バイト)。
    expected = "Basic " + base64.b64encode("user:pass:word-é".encode("latin-1")).decode()
    assert [request.headers["authorization"] for request in server.requests] == [expected] * 2


def test_no_authorization_header_is_sent_without_credentials(
    server: LocalHttpServer, relay: OpenSearchRequestRelay
) -> None:
    relay.get("/", None)

    assert "authorization" not in server.requests[0].headers


def test_the_password_is_not_in_the_repr_of_the_relay(server: LocalHttpServer) -> None:
    relay = OpenSearchRequestRelay(
        make_config(server.url, username="user", password=SENTINEL_PASSWORD), ca_certs=None
    )

    assert SENTINEL_PASSWORD not in repr(relay)
    assert SENTINEL_PASSWORD not in repr(vars(relay))
    relay.close()


# --- ログ ---


@pytest.mark.usefixtures("restore_logging")
def test_neither_the_path_nor_the_body_nor_the_password_is_logged_even_at_debug(
    server: LocalHttpServer,
) -> None:
    """本番と同じログ設定(`configure_logging`。urllib3 は ERROR 以上)で、DEBUG にして確かめる。"""
    stream = io.StringIO()
    configure_logging(level="DEBUG", stream=stream)
    collector = RecordsCollector()
    logging.getLogger().addHandler(collector)
    server.enqueue(StubReply(200, b"{}"), StubReply(500, b"{}"))
    path = f"/{SENTINEL_PATH}/_search?q={SENTINEL_PATH}"
    config = make_config(server.url, username="user", password=SENTINEL_PASSWORD)
    unreachable = OpenSearchRequestRelay(
        make_config(
            f"http://127.0.0.1:{closed_port()}", username="user", password=SENTINEL_PASSWORD
        ),
        ca_certs=None,
    )
    relay = OpenSearchRequestRelay(config, ca_certs=None)

    relay.get(path, SENTINEL_BODY)  # 成功
    relay.get(path, SENTINEL_BODY)  # OpenSearch の 500
    with pytest.raises(RelayUnavailableError):
        unreachable.get(path, SENTINEL_BODY)  # 接続できない
    with pytest.raises(RelayGuardViolationError):
        relay.get(f"@{SENTINEL_PATH}/", SENTINEL_BODY)  # ガード違反
    relay.close()
    unreachable.close()

    captured_text = stream.getvalue()
    assert "opensearch request relayed: method=GET status=200" in captured_text  # 捕捉できている
    assert "opensearch request failed: method=GET error=" in captured_text
    assert "guard violated: reason=path" in captured_text
    for secret in (SENTINEL_PATH, SENTINEL_BODY, SENTINEL_PASSWORD):
        assert_secret_absent(secret, records=collector.records, captured_text=captured_text)
