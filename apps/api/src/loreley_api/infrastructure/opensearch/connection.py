"""OpenSearch クライアントの生成(C 3.7。D 4.8 の 3 層目)。`main.py` だけが呼ぶ。

2 つのクライアントを起動時に作る(**接続はしない**。OpenSearch が落ちていても起動する)。
- 読み取り用: Reader が使う。再試行は `max_retries` まで(接続エラー・`retry_on_status`)。
  読み取りのタイムアウトは再試行しない。
- プローブ用: `cluster.health` だけ(EP-13)。短いタイムアウトで、再試行しない。

生のクライアントはここで許可リストのラッパーに包み、外へ出さない(閉じる関数だけ返す)。
ノードの探索(sniff)はしない。
"""

from collections.abc import Callable
from dataclasses import dataclass

from opensearchpy import Connection, OpenSearch

from loreley_api.infrastructure.opensearch.config import OpenSearchConnectionConfig
from loreley_api.infrastructure.opensearch.readonly_client import ReadOnlyOpenSearch

# A 5.6 の「429・5xx」より狭く、再試行の意味がある 5 値に限る(C 3.7)。
READ_RETRY_ON_STATUS = (429, 500, 502, 503, 504)
# `opensearch` の枠(16)・`probe` の枠(8)と同じ(C 8.1)。
READ_POOL_MAXSIZE = 16
PROBE_POOL_MAXSIZE = 8


@dataclass(frozen=True)
class ReadOnlyConnection:
    client: ReadOnlyOpenSearch
    close: Callable[[], None]


def resolve_ca_certs(config: OpenSearchConnectionConfig) -> str | None:
    """検証に使う CA の証明書ファイルのパスを決める(C 3.8)。検証しないときは `None`。

    明示した `ca_certs_path` を優先し、なければ opensearch-py の既定と同じもの
    (`SSL_CERT_FILE` → `SSL_CERT_DIR` → certifi)にする。読み取り用クライアントと、EP-15 の
    中継の層(`urllib3` を直接使う)で、同じ環境で同じ CA を信頼するため(中継だけが検証に失敗して
    503 になることを避ける)。決め方は opensearch-py の実装を使い、複製しない。

    `verify_certs=False` のときは CA を渡さない(opensearch-py も渡さない)。渡すと、`SSL_CERT_DIR` が
    ディレクトリを指す環境で、検証しないのにファイルとして読もうとして失敗するため。
    なお `SSL_CERT_DIR` のディレクトリは、検証するときは opensearch-py でも `ca_certs`(ファイル)
    として渡されて失敗する(両者で同じ挙動。既存の制約)。
    """
    if not config.verify_certs:
        return None
    if config.ca_certs_path is not None:
        return config.ca_certs_path
    return Connection.default_ca_certs()


def create_read_connection(config: OpenSearchConnectionConfig) -> ReadOnlyConnection:
    return _create(
        config,
        timeout_seconds=config.request_timeout_seconds,
        max_retries=config.max_retries,
        retry_on_status=READ_RETRY_ON_STATUS,
        pool_maxsize=READ_POOL_MAXSIZE,
    )


def create_probe_connection(config: OpenSearchConnectionConfig) -> ReadOnlyConnection:
    return _create(
        config,
        timeout_seconds=config.probe_timeout_seconds,
        max_retries=0,
        retry_on_status=(),
        pool_maxsize=PROBE_POOL_MAXSIZE,
    )


def _create(
    config: OpenSearchConnectionConfig,
    *,
    timeout_seconds: float,
    max_retries: int,
    retry_on_status: tuple[int, ...],
    pool_maxsize: int,
) -> ReadOnlyConnection:
    http_auth = None
    if config.username is not None and config.password is not None:
        http_auth = (config.username, config.password)
    raw_client = OpenSearch(
        hosts=[config.url],
        http_auth=http_auth,
        verify_certs=config.verify_certs,
        ca_certs=config.ca_certs_path,
        timeout=timeout_seconds,
        max_retries=max_retries,
        # 読み取りのタイムアウトは再試行しない(A 5.6)。
        retry_on_timeout=False,
        retry_on_status=retry_on_status,
        pool_maxsize=pool_maxsize,
    )
    return ReadOnlyConnection(client=ReadOnlyOpenSearch(raw_client), close=raw_client.close)
