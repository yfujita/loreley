"""接続・要求・リダイレクト・本文の読み取り(Web 設計書 7章・4.2。CW-P-10・12・28・39)。

urllib3 の低水準の `HTTPConnection`・`HTTPSConnection` を使い、接続は 1 要求 1 本で再利用しない。
プールと `Retry` は使わない(接続先の固定・期限・リダイレクト・リトライを自前で制御するため)。

このモジュールは URL を解釈しない。呼び出し側が分解した `RequestTarget` を受け取り、リダイレクトの
`Location` の解決と、範囲・robots の検査は、注入された `follow` が行う(設計 5.2・7.6。URL を 2 回
分解すると、検査した先と接続する先がずれうる)。接続先の検査だけは呼び出し側に任せず、ここで各段に行う。

**urllib3・`http.client`・`ssl` の内部への依存**(版を上げるときは `tests/connectors/web/` で
確かめる): `HTTPConnection._new_conn`・`response_class`、`SSLSocket.suppress_ragged_eofs`、
`HTTPResponse.fp`・`chunked`、urllib3 の応答の `_fp`・`_decoder` と各デコーダの
`_obj`・`_state`・`_decoders`。
"""

import http.client
import logging
import re
import socket
import ssl
import time
import zlib
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from urllib3 import HTTPHeaderDict
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.exceptions import (
    ConnectTimeoutError,
    DecodeError,
    HTTPError,
    NewConnectionError,
    ProtocolError,
)
from urllib3.exceptions import SSLError as Urllib3SSLError
from urllib3.exceptions import TimeoutError as Urllib3TimeoutError
from urllib3.response import (
    DeflateDecoder,
    GzipDecoder,
    GzipDecoderState,
    HTTPResponse,
    MultiDecoder,
)
from urllib3.util.response import assert_header_parsing

from loreley_crawler.common.log_context import ContextLogger
from loreley_crawler.connectors.interface import RESOURCE_EXHAUSTED_ERRNOS, errno_name
from loreley_crawler.connectors.web.address_guard import (
    AddressDenied,
    AddressGuard,
    IpAddress,
    ResolutionFailed,
    WebNet,
)
from loreley_crawler.connectors.web.deadline import DeadlineGuard
from loreley_crawler.connectors.web.pacing import (
    RETRY_AFTER_STATUS_CODES,
    Origin,
    Pacer,
    parse_retry_after,
)
from loreley_crawler.connectors.web.redaction import to_display_url
from loreley_crawler.connectors.web.retry import FailureKind, TransportError
from loreley_crawler.connectors.web.settings import WebSettings

logger = ContextLogger(logging.getLogger("loreley_crawler.connectors.web"))

_DEFAULT_PORTS = {"http": 80, "https": 443}
_REDIRECT_STATUS_CODES = frozenset({301, 302, 303, 307, 308})
# 同じ URL で出し分けるサイトからは、リンクを辿れる HTML を受けたいので、ほかは q を下げる。
_ACCEPT = (
    "text/html,application/xhtml+xml,text/plain,text/markdown,"
    "application/pdf;q=0.9,text/csv;q=0.9,text/tab-separated-values;q=0.9,"
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document;q=0.9,"
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;q=0.9,"
    "application/vnd.openxmlformats-officedocument.presentationml.presentation;q=0.9,"
    "*/*;q=0.1"
)
# `br`・`zstd` は追加のライブラリが要るので受け付けない。
_ACCEPT_ENCODING = "gzip, deflate"
_DECODABLE_ENCODINGS = frozenset({"gzip", "x-gzip", "deflate"})
_READ_CHUNK_BYTES = 64 * 1024
_CONTENT_LENGTH = re.compile(r"[0-9]+")
_CONTENT_LENGTH_MAX_DIGITS = 18


@dataclass(frozen=True)
class RequestTarget:
    """要求の宛先。`url`(正規化後)と残りの 4 項目は、呼び出し側が 1 回の分解で作ること。"""

    url: str
    scheme: str
    host: str  # IPv6 は角括弧なし
    port: int
    request_target: str  # パスとクエリ

    def __post_init__(self) -> None:
        if self.scheme not in _DEFAULT_PORTS:
            raise ValueError("scheme must be http or https")
        if not self.host or not 1 <= self.port <= 65535:
            raise ValueError("host and port are required")
        if not self.request_target.startswith("/"):
            raise ValueError("request_target must start with '/'")

    @property
    def origin(self) -> Origin:
        return (self.scheme, self.host, self.port)


@dataclass(frozen=True)
class ResponseHead:
    status: int
    headers: HTTPHeaderDict  # 名前の大文字小文字を区別しない。`Set-Cookie` は含まない
    content_length: int | None
    url: str  # この応答を返した段の URL(`body_policy` が本文を読むかを決めるため)

    def header(self, name: str) -> str | None:
        """同じ名前のヘッダが複数あれば、`, ` でつないだ値。"""
        return self.headers.get(name)

    def header_values(self, name: str) -> list[str]:
        """同じ名前のヘッダの値を、ヘッダごとに返す。"""
        return self.headers.getlist(name)


@dataclass(frozen=True)
class BodyLimit:
    """本文を読む上限(展開後のバイト数)。

    超えたとき、`truncate=False` なら `BODY_TOO_LARGE`、`True` なら先頭だけを返す(robots.txt)。
    """

    max_bytes: int
    truncate: bool = False


@dataclass(frozen=True)
class Response:
    """リダイレクトを辿り終えた応答。3xx のままなのは、辿らない 3xx(`Location` がないなど)。"""

    target: RequestTarget
    head: ResponseHead
    body: bytes | None  # `body_policy` が None を返したときは None
    truncated: bool = False
    # 要求した URL からここまでの途中の宛先(`target` は含まない)
    redirected_from: tuple[RequestTarget, ...] = ()

    @property
    def status(self) -> int:
        return self.head.status

    def header(self, name: str) -> str | None:
        return self.head.header(name)


# 応答のヘッダを見て、本文を読むかどうかと上限を決める。
type BodyPolicy = Callable[[ResponseHead], BodyLimit | None]
# (いまの宛先, `Location` の値)から次の宛先を返す。辿ってはいけないときは例外を送出する。
type FollowRedirect = Callable[[RequestTarget, str], RequestTarget]


@dataclass(frozen=True)
class _Redirect:
    location: str


class _IncompleteHeaders(http.client.HTTPException):
    """ヘッダの終わりの空行の前に、接続が閉じられた。"""


class _LineRecorder:
    def __init__(self, fp) -> None:
        self._fp = fp
        self.last_line = b""

    def readline(self, *args) -> bytes:
        self.last_line = self._fp.readline(*args)
        return self.last_line

    def close(self) -> None:
        self._fp.close()


class _CheckedHttplibResponse(http.client.HTTPResponse):
    """`http.client` が黙って受け入れるヘッダの異常を、例外にする。

    - ヘッダの途中で閉じられた応答は、本文が空の正常な応答に見える(リンクを失い、削除につながる)。
    - 解析できないヘッダ行は、`http.client` は無視し、urllib3 は URL つきの警告を出すだけ。
    """

    def begin(self) -> None:
        raw_fp = self.fp
        recorder = _LineRecorder(raw_fp)
        self.fp = recorder
        try:
            super().begin()
        finally:
            # 状態行が不正なときは、`begin` の中で閉じて `fp` が None になる。
            if self.fp is recorder:
                self.fp = raw_fp
        if recorder.last_line not in (b"\r\n", b"\n"):
            raise _IncompleteHeaders
        assert_header_parsing(self.headers)


class _PinnedConnection:
    """検査済みのアドレスに接続する。ソケットは、接続の前に `DeadlineGuard` に登録する。

    `host` は元のホスト名のままなので、`Host` ヘッダ・SNI・証明書の検証は元のホスト名で行われる。
    """

    response_class = _CheckedHttplibResponse

    def __init__(
        self,
        *args,
        addresses: tuple[IpAddress, ...],
        deadline: DeadlineGuard,
        connect_timeout_secs: float,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self._addresses = addresses
        self._deadline = deadline
        self._connect_timeout_secs = connect_timeout_secs

    def _new_conn(self) -> socket.socket:
        # 接続の待ちは、全アドレスの合計で数える。
        connect_until = time.monotonic() + self._connect_timeout_secs
        last_error: OSError = TimeoutError()
        for address in self._addresses:
            wait_secs = min(connect_until - time.monotonic(), self._deadline.remaining_secs())
            if wait_secs <= 0:
                last_error = TimeoutError()
                break
            try:
                return self._connect_to(address, wait_secs)
            except OSError as error:
                last_error = error
                # 後のアドレスの失敗(タイムアウトなど)で、資源の不足が隠れないようにする。
                if _is_out_of_resources(error):
                    break
        if isinstance(last_error, TimeoutError):
            raise ConnectTimeoutError(self, "connect timed out") from last_error
        raise NewConnectionError(self, "failed to connect") from last_error

    def _connect_to(self, address: IpAddress, wait_secs: float) -> socket.socket:
        family = socket.AF_INET6 if address.version == 6 else socket.AF_INET
        sock = socket.socket(family, socket.SOCK_STREAM)
        try:
            self._deadline.register(sock)
            for option in self.socket_options or ():
                sock.setsockopt(*option)
            sock.settimeout(wait_secs)
            sock.connect((str(address), self.port))
            # 接続の前に期限が切れると、`shutdown` が何も止めないまま接続が成功し、以降の受信を
            # 期限で打ち切れない。
            if self._deadline.expired:
                raise TimeoutError
            sock.settimeout(self.timeout)
        except BaseException:
            sock.close()
            raise
        return sock


class _PinnedHTTPConnection(_PinnedConnection, HTTPConnection):
    pass


class _PinnedHTTPSConnection(_PinnedConnection, HTTPSConnection):
    def connect(self) -> None:
        super().connect()
        # 既定では、close_notify のない切断が正常な終わり(`b""`)になり、長さを示さない本文の
        # 途中切断を見分けられない(設計 7.5)。
        self.sock.suppress_ragged_eofs = False


class Transport:
    """Connector のインスタンスごとに 1 つ作る。呼ぶのは Job Runner のスレッドだけ。"""

    def __init__(self, settings: WebSettings, *, pacer: Pacer, net: WebNet | None = None) -> None:
        self._settings = settings
        self._pacer = pacer
        self._addresses = AddressGuard(settings, net if net is not None else WebNet())
        # 検証は常に行う。社内 CA は、システムの信頼ストアに追加する(設計 7.7)。
        self._ssl_context = ssl.create_default_context()
        if settings.ca_bundle_path is not None:
            self._ssl_context.load_verify_locations(cafile=settings.ca_bundle_path)

    def request(
        self,
        target: RequestTarget,
        *,
        follow: FollowRedirect,
        body_policy: BodyPolicy,
        max_redirects: int | None = None,
    ) -> Response:
        """`GET` を送り、リダイレクトを辿った先の応答を返す。失敗は `TransportError`。

        各段で、中断の確認とペーシング、期限、接続先の検査を新しく適用する。`follow` は期限の外で
        呼ぶので、中で別の要求(robots.txt)を送れる。`follow`・`body_policy` の例外と
        `ConnectorInterrupted` は、そのまま伝わる。
        """
        redirect_limit = self._settings.max_redirects if max_redirects is None else max_redirects
        current = target
        redirected_from: list[RequestTarget] = []
        while True:
            outcome = self._request_once(current, body_policy)
            if isinstance(outcome, Response):
                return replace(outcome, redirected_from=tuple(redirected_from))
            # 超える段では `follow` を呼ばない(中で robots.txt の要求が起きるため)。
            if len(redirected_from) >= redirect_limit:
                raise TransportError(
                    FailureKind.TOO_MANY_REDIRECTS, "too many redirects", current.url
                )
            next_target = follow(current, outcome.location)
            redirected_from.append(current)
            # ループは、この要求の連鎖の中だけで見る。
            if any(next_target.url == passed.url for passed in redirected_from):
                raise TransportError(FailureKind.REDIRECT_LOOP, "redirect loop", next_target.url)
            current = next_target

    def _request_once(self, target: RequestTarget, body_policy: BodyPolicy) -> Response | _Redirect:
        self._pacer.wait(target.origin)
        # 待ちの後に出す(まだ送っていない要求を、送ったように見せない)。応答がなくても対象が
        # 分かるように、通信(名前解決を含む)の前に出し、この時間は期限に数えない。
        logger.info("要求を送る: %s", to_display_url(target.url))
        deadline = DeadlineGuard(self._settings.request_deadline_seconds)
        try:
            try:
                outcome = self._exchange(target, body_policy, deadline)
            finally:
                deadline.disarm()
                self._pacer.finished(target.origin)
        except Exception as error:
            if deadline.expired:
                raise _deadline_error(target) from None
            failure = _as_transport_error(error, target.url)
            if failure is None:
                raise
            # 元の例外の文字列には URL・ホスト・応答の内容が入るので、連鎖に残さない。
            raise failure from None
        # 期限で切った応答は、成功のように返ることがある。
        if deadline.expired:
            raise _deadline_error(target)
        return outcome

    def _exchange(
        self, target: RequestTarget, body_policy: BodyPolicy, deadline: DeadlineGuard
    ) -> Response | _Redirect:
        addresses = self._addresses.resolve(
            target.host, target.port, remaining_secs=deadline.remaining_secs()
        )
        connection = self._new_connection(target, addresses, deadline)
        try:
            connection.request(
                "GET",
                target.request_target,
                headers=self._request_headers(target),
                preload_content=False,
            )
            response = connection.getresponse()
            try:
                return self._handle_response(target, response, body_policy)
            finally:
                response.close()
        finally:
            connection.close()

    def _new_connection(
        self, target: RequestTarget, addresses: tuple[IpAddress, ...], deadline: DeadlineGuard
    ) -> HTTPConnection:
        options = {
            "addresses": addresses,
            "deadline": deadline,
            "connect_timeout_secs": self._settings.connect_timeout_seconds,
            # 1 回の受信ごとの待ち。期限そのものは `DeadlineGuard` が守る。
            "timeout": min(self._settings.read_timeout_seconds, deadline.remaining_secs()),
        }
        if target.scheme == "https":
            # 接続先は検査済みの IP で、SNI と証明書の検証は元のホスト名で行う(設計 4.2)。
            # `assert_hostname` は渡さない(渡すと urllib3 が OpenSSL の `check_hostname` を切る)。
            return _PinnedHTTPSConnection(
                target.host,
                target.port,
                ssl_context=self._ssl_context,
                server_hostname=target.host,
                **options,
            )
        return _PinnedHTTPConnection(target.host, target.port, **options)

    def _request_headers(self, target: RequestTarget) -> dict[str, str]:
        """毎回この組だけを送る(`Referer`・`Cookie`・`Authorization` は送らない)。"""
        host = f"[{target.host}]" if ":" in target.host else target.host
        if target.port != _DEFAULT_PORTS[target.scheme]:
            host = f"{host}:{target.port}"
        return {
            "Host": host,
            "User-Agent": self._settings.user_agent,
            "Accept": _ACCEPT,
            "Accept-Encoding": _ACCEPT_ENCODING,
            "Connection": "close",
        }

    def _handle_response(
        self, target: RequestTarget, response: HTTPResponse, body_policy: BodyPolicy
    ) -> Response | _Redirect:
        head = _response_head(response, target.url)
        if head.status in RETRY_AFTER_STATUS_CODES:
            retry_after_secs = parse_retry_after(head.header("retry-after"), datetime.now(UTC))
            if retry_after_secs is not None:
                self._pacer.defer(target.origin, retry_after_secs)
        if head.status in _REDIRECT_STATUS_CODES:
            location = _redirect_location(response, target.url)
            if location:
                return _Redirect(location)
        limit = body_policy(head)
        if limit is None:
            return Response(target, head, body=None)
        body, truncated = _read_body(response, head, limit, target.url)
        return Response(target, head, body=body, truncated=truncated)


def _bad_response(detail: str, url: str) -> TransportError:
    return TransportError(FailureKind.BAD_RESPONSE, detail, url)


def _deadline_error(target: RequestTarget) -> TransportError:
    return TransportError(FailureKind.TIMEOUT, "request deadline exceeded", target.url)


def _response_head(response: HTTPResponse, url: str) -> ResponseHead:
    # `http.client` と urllib3 で本文の区切りの解釈が分かれる値は、受け付けない。
    codings = [value.lower() for value in response.headers.getlist("transfer-encoding")]
    if codings not in ([], ["chunked"], ["identity"]):
        raise _bad_response("Transfer-Encoding", url)
    # 末尾の空白などは urllib3 の値からは消えるが、`http.client` は chunked と読まず、区切りの行が
    # 本文に混じる。
    if response.chunked != response._fp.chunked:
        raise _bad_response("Transfer-Encoding", url)
    content_length = None
    if codings != ["chunked"]:
        content_length = _parse_content_length(response.headers.getlist("content-length"), url)
    headers = response.headers.copy()
    headers.discard("set-cookie")
    headers.discard("set-cookie2")
    return ResponseHead(response.status, headers, content_length, url)


def _parse_content_length(values: list[str], url: str) -> int | None:
    """urllib3 は数値でない値を黙って無視するので、ここで拒否する。"""
    if not values:
        return None
    items = [item.strip() for value in values for item in value.split(",")]
    if not all(
        _CONTENT_LENGTH.fullmatch(item) and len(item) <= _CONTENT_LENGTH_MAX_DIGITS
        for item in items
    ):
        raise _bad_response("Content-Length", url)
    lengths = {int(item) for item in items}
    if len(lengths) != 1:
        raise _bad_response("Content-Length", url)
    return lengths.pop()


def _redirect_location(response: HTTPResponse, url: str) -> str | None:
    values = set(response.headers.getlist("location"))
    if len(values) > 1:
        raise _bad_response("Location", url)
    if not values:
        return None
    # `http.client` はヘッダを latin-1 で読む。符号化せずに送られた非 ASCII は UTF-8 とみなす。
    # UTF-8 でなければ、化けた URL を辿ると「存在しない」と誤るので、失敗にする。
    try:
        return values.pop().encode("latin-1").decode("utf-8")
    except UnicodeError:
        raise _bad_response("Location", url) from None


def _read_body(
    response: HTTPResponse, head: ResponseHead, limit: BodyLimit, url: str
) -> tuple[bytes, bool]:
    """本文を展開しながら読む。返り値の 2 つ目は、上限で打ち切ったかどうか。

    `read(amt)`・`stream` は少しずつ届く応答で戻らないので、`read1` を使う。
    """
    codings = [
        coding.strip().lower()
        for value in response.headers.getlist("content-encoding")
        for coding in value.split(",")
    ]
    is_encoded = codings not in ([], [""], ["identity"])
    # urllib3 は知らない符号化を展開せずに素通しするので、本文として扱う前に拒否する。
    if is_encoded and not _DECODABLE_ENCODINGS.issuperset(codings):
        raise TransportError(FailureKind.DECODE_ERROR, "Content-Encoding", url)

    too_large = TransportError(FailureKind.BODY_TOO_LARGE, "body exceeds the limit", url)
    declared_length = head.content_length
    if not limit.truncate and declared_length is not None and declared_length > limit.max_bytes:
        raise too_large

    chunks: list[bytes] = []
    num_bytes = 0
    while chunk := response.read1(_READ_CHUNK_BYTES, decode_content=True):
        # `Content-Length: 5, 5` は urllib3 だけが 5 と読み、`http.client` は接続の終わりまで
        # 読むので、超過が分かる。
        if response.length_remaining is not None and response.length_remaining < 0:
            raise _bad_response("longer than Content-Length", url)
        if num_bytes + len(chunk) > limit.max_bytes:
            if not limit.truncate:
                raise too_large
            chunks.append(chunk[: limit.max_bytes - num_bytes])
            return b"".join(chunks), True
        chunks.append(chunk)
        num_bytes += len(chunk)

    # ここからは、`read1` が `b""` を返した後。本当に終わりまで届いたかを確かめる。
    if response.length_remaining:
        raise TransportError(FailureKind.TRUNCATED, "shorter than Content-Length", url)
    received_nothing = response.tell() == 0
    if is_encoded and not received_nothing and not _is_decoding_complete(response._decoder):
        # 圧縮データが途中で終わっても、urllib3 は例外を出さずに途中までを返す(CW-U-25)。
        # 長さを示さない応答では通信の途中の切断でも起きるので、リトライの対象にする。
        is_close_delimited = head.content_length is None and not response.chunked
        kind = FailureKind.TRUNCATED if is_close_delimited else FailureKind.DECODE_ERROR
        raise TransportError(kind, "incomplete compressed body", url)
    return b"".join(chunks), False


def _is_decoding_complete(decoder: object) -> bool:
    """知らないデコーダは、終わっていないとみなす。"""
    if isinstance(decoder, GzipDecoder):
        # `SWALLOW_DATA` は、1 つ目以降のメンバーを読み終えた後の余分なバイトを捨てている状態。
        return decoder._state == GzipDecoderState.SWALLOW_DATA or decoder._obj.eof
    if isinstance(decoder, DeflateDecoder):
        return decoder._obj.eof
    if isinstance(decoder, MultiDecoder):
        return all(_is_decoding_complete(layer) for layer in decoder._decoders)
    return False


def _is_out_of_resources(error: BaseException | None) -> bool:
    return isinstance(error, OSError) and error.errno in RESOURCE_EXHAUSTED_ERRNOS


def _as_transport_error(error: Exception, url: str) -> TransportError | None:
    """通信の例外を `TransportError` にする。通信の例外でなければ None。"""
    if isinstance(error, TransportError):
        return error
    detail = type(error).__name__
    match error:
        # 上から順に判定する(`NewConnectionError` は `ConnectTimeoutError` の子、
        # `RemoteDisconnected` は `ConnectionError` と `HTTPException` の両方の子)。
        case AddressDenied():
            kind = FailureKind.ADDRESS_DENIED
        case ResolutionFailed():
            kind, detail = FailureKind.CONNECT, error.reason
            if error.is_resource_exhausted:
                kind = FailureKind.RESOURCE_EXHAUSTED
        case NewConnectionError():
            kind = FailureKind.CONNECT
            if _is_out_of_resources(error.__cause__):
                kind = FailureKind.RESOURCE_EXHAUSTED
            if isinstance(error.__cause__, OSError):
                detail = f"{detail} {errno_name(error.__cause__)}"
        case Urllib3TimeoutError() | TimeoutError():
            kind = FailureKind.TIMEOUT
        case ssl.SSLCertVerificationError():
            kind = FailureKind.TLS_VERIFICATION
        case (
            _IncompleteHeaders()
            | http.client.IncompleteRead()
            | ProtocolError()
            | Urllib3SSLError()
            | ssl.SSLEOFError()
            | ssl.SSLZeroReturnError()
            | ConnectionError()
        ):
            kind = FailureKind.TRUNCATED
        # urllib3 は展開の最後の `flush` を `try` の外で呼ぶので、`zlib.error` がそのまま出うる。
        case DecodeError() | zlib.error():
            kind = FailureKind.DECODE_ERROR
        case HTTPError() | http.client.HTTPException():
            kind = FailureKind.BAD_RESPONSE
        case ssl.SSLError():
            kind = FailureKind.CONNECT
        case OSError():
            kind, detail = FailureKind.CONNECT, f"{detail} {errno_name(error)}"
            if _is_out_of_resources(error):
                kind = FailureKind.RESOURCE_EXHAUSTED
        case _:
            return None
    return TransportError(kind, detail, url)
