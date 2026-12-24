"""OpenAI 互換の `chat/completions` を呼ぶ LLM クライアント(arch 7.7)。

SDK は使わない。再試行は呼び出し側(要約ワーカー)が行うため、1 回の `generate` で送るのは 1 回。
R9: ログに出すのは、失敗の種別、HTTP ステータス、例外のクラス名、固定文と、エラー応答の
`error.type`・`error.code`(`KNOWN_ERROR_LABELS` の値だけ)。例外のメッセージと
応答の本文のほかの項目には、接続先や文書の内容が入りうる。
"""

import json
import logging
import math
import time
from dataclasses import dataclass, field

import httpx2

from loreley_indexer.common.errors import IndexerError
from loreley_indexer.infrastructure.llm.client import (
    LlmClient,
    LlmCompletion,
    LlmFailure,
    LlmFailureKind,
    LlmResult,
)

logger = logging.getLogger(__name__)

# 接続先が出力の上限を守らなくても、Indexer のメモリを使い切らないための上限。
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_ERROR_BODY_BYTES = 64 * 1024
# タイムアウトは読み取り 1 回ごとなので、少しずつ届くエラー本文でワーカーが止まらないようにする。
ERROR_BODY_DEADLINE_SECONDS = 5.0
# 文書の内容や API キーがログに混ざらないように、この値だけを出す。形の検査では、接続先が
# 返した機密の語を区別できない。OpenAI と Ollama のエラーの値で、増やすときは出典を確かめる。
KNOWN_ERROR_LABELS = frozenset(
    {
        "api_error",
        "api_key_spend_limit_exceeded",
        "context_length_exceeded",
        "credit_balance_exhausted",
        "insufficient_quota",
        "invalid_prompt",
        "invalid_request_error",
        "model_not_found",
        "not_found_error",
        "organization_spend_limit_exceeded",
        "organization_usage_limit_exceeded",
        "project_spend_limit_exceeded",
        "rate_limit_error",
        "rate_limit_exceeded",
        "server_is_overloaded",
        "service_unavailable_error",
        "slow_down",
        "unsupported_parameter",
    }
)
UNKNOWN_ERROR_LABEL = "-"
INVALID_ENVIRONMENT_MESSAGE = (
    "invalid LLM client environment (check the proxy and certificate settings)"
)


class LlmClientEnvironmentError(IndexerError):
    """環境変数のプロキシ・証明書の設定から HTTP クライアントを作れない。メッセージは固定文。"""


@dataclass(frozen=True)
class OpenAICompatibleConfig:
    base_url: str  # `/v1` まで含み、末尾の `/` はない
    model: str
    api_key: str | None = field(repr=False)  # None なら `Authorization` を送らない
    timeout_seconds: float  # 接続・読み取りなどの段階ごと。2xx の本文は、全体の期限にも使う
    max_completion_tokens: int


class OpenAICompatibleLlmClient(LlmClient):
    """環境変数のプロキシと証明書の設定に従う(`trust_env` は既定のまま)。"""

    def __init__(self, config: OpenAICompatibleConfig) -> None:
        self._config = config
        http_client = _create_http_client(config)
        # `except` の外で送出し、元の例外(プロキシの認証情報を含みうる)を連鎖させない。
        if http_client is None:
            raise LlmClientEnvironmentError(INVALID_ENVIRONMENT_MESSAGE)
        self._http = http_client

    def generate(self, prompt: str) -> LlmResult:
        try:
            return self._request_completion(prompt)
        except httpx2.TimeoutException as error:
            return _transport_failure(LlmFailureKind.TIMEOUT, error)
        except (httpx2.NetworkError, httpx2.ProtocolError, httpx2.ProxyError) as error:
            return _transport_failure(LlmFailureKind.CONNECTION, error)
        # `InvalidURL` は `HTTPError` の下位ではない。`UnicodeError` は、ホスト名やプロンプトを
        # 符号化できないときに、ライブラリから直接送出される。
        except (httpx2.HTTPError, httpx2.InvalidURL, UnicodeError) as error:
            return _transport_failure(LlmFailureKind.PROVIDER_ERROR, error)

    def close(self) -> None:
        self._http.close()

    def _request_completion(self, prompt: str) -> LlmResult:
        request_body = {
            "model": self._config.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": self._config.max_completion_tokens,
        }
        url = f"{self._config.base_url}/chat/completions"
        # 全体を一度に読まず、上限を超えた時点で打ち切るためにストリームで読む。
        with self._http.stream("POST", url, json=request_body) as response:
            if not response.is_success:
                return _status_failure(response)
            if _is_compressed(response):
                return _rejected_response("the response is compressed")
            # 読み取りのタイムアウトは 1 回ごとなので、少しずつ届く本文は全体の期限で打ち切る。
            deadline = time.monotonic() + self._config.timeout_seconds
            response_body = _read_up_to(response, MAX_RESPONSE_BYTES, deadline=deadline)
            if response_body is None:
                return _rejected_response("the response is too large")
        return self._parse_completion(response_body)

    def _parse_completion(self, response_body: bytes) -> LlmResult:
        try:
            payload = json.loads(response_body)
        except (ValueError, RecursionError):  # 深い入れ子は `RecursionError`
            return _rejected_response("the response is not valid JSON")

        match payload:
            case {"choices": [{"message": dict(message)} as choice, *_]}:
                pass
            case _:
                return _rejected_response("the response has no choice with a message")

        if message.get("refusal") not in (None, ""):
            return _rejected_response("the model refused to answer")
        finish_reason = choice.get("finish_reason")
        if finish_reason == "content_filter":
            return _rejected_response("the output was stopped by the content filter")

        content = message.get("content")
        if content is not None and not isinstance(content, str):
            return _rejected_response("the content is not a string")
        if content is None or not content.strip():
            if finish_reason == "length":
                return _rejected_response(
                    "the output was truncated by max_completion_tokens before any text"
                )
            return _rejected_response("the response has no text")

        model = payload.get("model")
        if model is None or (isinstance(model, str) and not model.strip()):
            model = self._config.model
        if not isinstance(model, str):
            return _rejected_response("the model name in the response is not a string")
        if not (_is_utf8_encodable(content) and _is_utf8_encodable(model)):
            return _rejected_response("the response has a surrogate character")
        return LlmCompletion(text=content, model=model)


def _is_utf8_encodable(text: str) -> bool:
    """`json.loads` は単独のサロゲート(`\\ud800` など)も受け付けるが、索引に書き戻せない。"""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _create_http_client(config: OpenAICompatibleConfig) -> httpx2.Client | None:
    """環境変数の設定が不正で作れなければ None。"""
    # 展開すると、本文の大きさの上限が効かない入力がある(gzip の終端の後に続くデータは、
    # zlib の内部にたまる)ため、圧縮を求めない。
    headers = {"Accept-Encoding": "identity"}
    if config.api_key:
        headers["Authorization"] = f"Bearer {config.api_key}"
    try:
        # リダイレクトは追わない(本文と API キーを、設定していない接続先へ送らない)。
        return httpx2.Client(
            headers=headers, timeout=config.timeout_seconds, follow_redirects=False
        )
    except (httpx2.InvalidURL, ValueError, ImportError, OSError):
        return None


def _is_compressed(response: httpx2.Response) -> bool:
    encoding = response.headers.get("content-encoding", "identity")
    return encoding.strip().lower() != "identity"


def _read_up_to(
    response: httpx2.Response, max_bytes: int, *, deadline: float = math.inf
) -> bytes | None:
    """本文を展開せずに読む。`max_bytes` を超えたら None。

    `deadline`(`time.monotonic()`)を過ぎてから届いた分があれば `httpx2.ReadTimeout`。
    """
    received = bytearray()
    for chunk in response.iter_raw():
        received += chunk
        if len(received) > max_bytes:
            return None
        if time.monotonic() > deadline:
            raise httpx2.ReadTimeout("the response body did not arrive in time")
    return bytes(received)


def _status_failure(response: httpx2.Response) -> LlmFailure:
    error_type, error_code = _read_error_labels(response)
    logger.warning(
        "llm request failed: kind=%s status=%d error_type=%s error_code=%s",
        LlmFailureKind.PROVIDER_ERROR,
        response.status_code,
        error_type,
        error_code,
    )
    return LlmFailure(LlmFailureKind.PROVIDER_ERROR)


def _read_error_labels(response: httpx2.Response) -> tuple[str, str]:
    """エラー応答の `error.type` と `error.code`。原因の区別に使う。

    読めなくても、失敗の種別は変えない(ステータスは分かっているため)。
    """
    if _is_compressed(response):
        return UNKNOWN_ERROR_LABEL, UNKNOWN_ERROR_LABEL
    try:
        deadline = time.monotonic() + ERROR_BODY_DEADLINE_SECONDS
        body = _read_up_to(response, MAX_ERROR_BODY_BYTES, deadline=deadline)
        payload = None if body is None else json.loads(body)
    except (httpx2.HTTPError, ValueError, RecursionError):
        payload = None
    match payload:
        case {"error": dict(error)}:
            return _error_label(error.get("type")), _error_label(error.get("code"))
    return UNKNOWN_ERROR_LABEL, UNKNOWN_ERROR_LABEL


def _error_label(value: object) -> str:
    if isinstance(value, str) and value in KNOWN_ERROR_LABELS:
        return value
    return UNKNOWN_ERROR_LABEL


def _transport_failure(kind: LlmFailureKind, error: Exception) -> LlmFailure:
    logger.warning("llm request failed: kind=%s error=%s", kind, type(error).__name__)
    return LlmFailure(kind)


def _rejected_response(reason: str) -> LlmFailure:
    """`reason` は固定文にする(応答の内容を入れない)。"""
    logger.warning(
        "llm response rejected: kind=%s reason=%s", LlmFailureKind.PROVIDER_ERROR, reason
    )
    return LlmFailure(LlmFailureKind.PROVIDER_ERROR)
