"""OpenSearch への読み取りのリクエスト(GET・HEAD)の中継(EP-15。C 2.3 (6)・3.8。D 4.8 の 4)。

opensearch-py を通さず、`urllib3` を直接使う別の経路。`transport.perform_request` は 4xx・5xx を
例外にし、本文を全部読み、HEAD を真偽値にし、再試行の設定に従うので、そのまま返すことと
上限での読み止めができないため。

読み取り専用の保証は、次の多重の仕組みで守る(C 2.3 (6)):
- 公開メソッドは `get(path, body)`・`head(path)`・`close()` だけ。メソッド・URL・ヘッダーを公開の
  引数で受けない。
- 送信は private の `_send_once` の 1 か所だけで、`get`・`head` がリテラル `"GET"`・`"HEAD"` で
  呼ぶ。
- `_send_once` の先頭で、メソッドが GET・HEAD 以外、またはパスが `is_relayable_path` の条件に
  反するときは、送らずに `RelayGuardViolationError` にする。層の外から `get`・`head` を直接
  呼ばれても、`@evil.example/` や `//host` の形で送り先が変わらないようにする。
- 送信の指定は `retries=False`・`redirect=False`・`preload_content=False`。
`tests/architecture/test_read_only_rules.py`(R8 の検査 (f))が、上の構造を AST で検査する。

応答の本文は、上限(`RELAY_RESPONSE_MAX_BYTES`)を 1 バイト超えた分まで読み、超えたら上限で切って
`truncated=True` にする。未読の本文が残る接続(上限で読み止めた・読み取りに失敗した・HEAD)は、
閉じてから返す。プールに戻した接続を使い回すと、読み残しで後の応答が壊れるため(HEAD の応答を
読まずに戻すと、次の要求が `ResponseNotReady` で失敗することを urllib3 2.8.0 で確認した)。

ログには、固定の操作名・メソッド・ステータス・例外クラス名だけを出す。パス・本文・応答・例外の
メッセージ(URL を含みうる)は出さない(R11)。urllib3 のロガーは `logging_setup` が ERROR 以上に
固定する。
"""

import logging
from typing import Literal
from urllib.parse import urlsplit

import urllib3

from loreley_api.common.request_path import is_relayable_path
from loreley_api.infrastructure.opensearch.config import OpenSearchConnectionConfig
from loreley_api.infrastructure.opensearch.ports import (
    RelayedResponse,
    RelayGuardViolationError,
    RelayUnavailableError,
)

logger = logging.getLogger(__name__)

# 応答の本文の上限(1 MiB。C 9章)。
RELAY_RESPONSE_MAX_BYTES = 1024 * 1024

# EP-15 の枠(`opensearch_request`。上限 4)より大きいが、変えない(C 8.4)。接続は使う分だけ作られる。
_POOL_MAXSIZE = 16
_ALLOWED_METHODS = frozenset({"GET", "HEAD"})


class OpenSearchRequestRelay:
    def __init__(self, config: OpenSearchConnectionConfig, *, ca_certs: str | None) -> None:
        """`ca_certs` は、`main` が `resolve_ca_certs` で決めた CA のパス(`config.ca_certs_path` は
        使わない)。opensearch-py と同じ CA を使うため、既定の解決をこのファイルでしない。
        """
        # 設定 URL のクエリ・フラグメントは使わない(後ろにパスを連結すると、URL が壊れるため)。
        url_parts = urlsplit(config.url)
        self._base_url = f"{url_parts.scheme}://{url_parts.netloc}{url_parts.path.rstrip('/')}"
        # 接続と読み取りそれぞれの上限(読み取りは 1 回の受信ごと。応答全体の期限ではない)。
        self._timeout = urllib3.Timeout(
            connect=config.request_timeout_seconds, read=config.request_timeout_seconds
        )
        # パスワードそのものは持たず、ヘッダーの値にして持つ(`repr`・ログへの混入を避ける)。
        self._authorization = _basic_authorization(config)
        self._pool = urllib3.PoolManager(
            num_pools=1,
            maxsize=_POOL_MAXSIZE,
            cert_reqs="CERT_REQUIRED" if config.verify_certs else "CERT_NONE",
            ca_certs=ca_certs,
        )

    def get(self, path: str, body: str | None) -> RelayedResponse:
        return self._send_once("GET", path, body)

    def head(self, path: str) -> RelayedResponse:
        return self._send_once("HEAD", path, None)

    def close(self) -> None:
        self._pool.clear()

    def _send_once(self, method: str, path: str, body: str | None) -> RelayedResponse:
        if method not in _ALLOWED_METHODS:
            raise _guard_violation("method")
        if not is_relayable_path(path):
            raise _guard_violation("path")

        # 孤立サロゲートは UTF-8 にできない(JSON の `\ud800`)。例外にせず置換する。
        payload = body.encode("utf-8", errors="replace") if body else None
        try:
            response = self._pool.request(
                method,
                f"{self._base_url}{path}",
                body=payload,
                headers=self._request_headers(has_body=payload is not None),
                timeout=self._timeout,
                retries=False,
                redirect=False,
                preload_content=False,
            )
            is_reusable = False
            try:
                if method == "GET":
                    content, truncated = _read_within_limit(response)
                    is_reusable = not truncated
                else:
                    content, truncated = b"", False
            finally:
                if not is_reusable:
                    response.close()
                response.release_conn()
        except (urllib3.exceptions.HTTPError, OSError) as error:
            logger.warning(
                "opensearch request failed: method=%s error=%s", method, type(error).__name__
            )
            # 例外のメッセージ・URL を、呼び出し元とログに持ち込まない。
            raise RelayUnavailableError from None

        logger.debug(
            "opensearch request relayed: method=%s status=%d truncated=%s",
            method,
            response.status,
            truncated,
        )
        return RelayedResponse(
            status=response.status,
            content_type=response.headers.get("Content-Type"),
            body=content.decode("utf-8", errors="replace"),
            truncated=truncated,
        )

    def _request_headers(self, *, has_body: bool) -> dict[str, str]:
        # `Accept-Encoding` は付けない(応答を圧縮させず、上限を実際のバイト数で測るため)。
        headers: dict[str, str] = {}
        if self._authorization is not None:
            headers["Authorization"] = self._authorization
        if has_body:
            headers["Content-Type"] = "application/json"
        return headers


def _basic_authorization(config: OpenSearchConnectionConfig) -> str | None:
    if config.username is None or config.password is None:
        return None
    # opensearch-py(読み取り用クライアント)と同じ作り方にして、同じ資格情報を同じ値にする。
    credentials = f"{config.username}:{config.password}"
    return urllib3.make_headers(basic_auth=credentials)["authorization"]


def _read_within_limit(response: urllib3.BaseHTTPResponse) -> tuple[bytes, bool]:
    """上限を 1 バイト超えた分まで読み、超えていれば上限で切る(超過の判定に 1 バイト多く読む)。"""
    data = response.read(RELAY_RESPONSE_MAX_BYTES + 1)
    if len(data) > RELAY_RESPONSE_MAX_BYTES:
        return data[:RELAY_RESPONSE_MAX_BYTES], True
    return data, False


def _guard_violation(reason: Literal["method", "path"]) -> RelayGuardViolationError:
    logger.error("opensearch request relay guard violated: reason=%s", reason)
    return RelayGuardViolationError(reason)
