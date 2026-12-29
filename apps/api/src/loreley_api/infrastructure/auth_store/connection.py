"""利用者と資格情報の索引に使うクライアントの生成。接続はしない。

読み取り専用のクライアント(`infrastructure.opensearch`)とは分ける。要求ごとの認証が待たされない
よう、タイムアウトを短くする。書き込みは、二重の適用を避けるため再試行しない。
"""

from opensearchpy import OpenSearch

from loreley_api.infrastructure.auth_store.config import AuthStoreConfig
from loreley_api.infrastructure.auth_store.store import OpenSearchAuthStore

REQUEST_TIMEOUT_SECONDS = 3.0
MAX_READ_RETRIES = 1
RETRY_ON_STATUS = (429, 500, 502, 503, 504)
# `auth`(16)と `password_hash`(2)の枠と、掃除のスレッド 1 本。
POOL_MAXSIZE = 19


def create_auth_store(config: AuthStoreConfig, *, ca_certs: str | None) -> OpenSearchAuthStore:
    return OpenSearchAuthStore(
        read_client=_create_client(config, ca_certs=ca_certs, max_retries=MAX_READ_RETRIES),
        write_client=_create_client(config, ca_certs=ca_certs, max_retries=0),
        users_index=config.users_index,
        sessions_index=config.sessions_index,
    )


def _create_client(
    config: AuthStoreConfig, *, ca_certs: str | None, max_retries: int
) -> OpenSearch:
    http_auth = None
    if config.username is not None and config.password is not None:
        http_auth = (config.username, config.password)
    return OpenSearch(
        hosts=[config.url],
        http_auth=http_auth,
        verify_certs=config.verify_certs,
        ca_certs=ca_certs,
        timeout=REQUEST_TIMEOUT_SECONDS,
        max_retries=max_retries,
        retry_on_timeout=False,
        retry_on_status=RETRY_ON_STATUS if max_retries else (),
        pool_maxsize=POOL_MAXSIZE,
    )
