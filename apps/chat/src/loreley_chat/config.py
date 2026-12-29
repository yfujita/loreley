"""設定の読み込みと起動時の検証(環境変数 `LORELEY_CHAT_*`。CAA 7.1)。

違反は `ConfigError`。表示はフィールド名と検証の種別だけで、値は出さない(秘密を含みうる)。
"""

import ipaddress
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import (
    BeforeValidator,
    Field,
    SecretStr,
    ValidationError,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError
from pydantic_settings import BaseSettings, SettingsConfigDict

MAX_PORT = 65_535
# 小文字にした後の `PUBLIC_ORIGIN`。末尾の `/` は 1 つだけ許す。
_PUBLIC_ORIGIN = re.compile(r"https://(?P<host>\[[0-9a-f:.]+\]|[a-z0-9._-]+)(:(?P<port>[0-9]+))?/?")
DEFAULT_HTTPS_PORT = 443
# 検索・取得・回答で 3 回要る。
MIN_LLM_MAX_CALLS = 3
MAX_LLM_MAX_CALLS = 100


class ConfigError(Exception):
    """起動を続けられない設定の違反。"""


def _normalize_log_level(value: object) -> object:
    return value.upper() if isinstance(value, str) else value


LogLevel = Annotated[
    Literal["DEBUG", "INFO", "WARNING", "ERROR"], BeforeValidator(_normalize_log_level)
]


def _invalid(error_type: str) -> PydanticCustomError:
    return PydanticCustomError(error_type, "invalid setting")


def _is_valid_mcp_url(url: str) -> bool:
    """`http://ホスト[:ポート]/パス` で、認証情報・クエリ・フラグメント・空白・制御文字がない。"""
    # 空白・制御文字は urllib が黙って取り除くものがあるので、先に弾く。
    if any(char.isspace() or unicodedata.category(char) == "Cc" for char in url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return (
        parts.scheme == "http"
        and bool(parts.hostname)
        and "@" not in parts.netloc
        and port != 0
        and parts.path.startswith("/")
        and "?" not in url
        and "#" not in url
    )


def _is_valid_auth_api_url(url: str) -> bool:
    """固定のパスを足して使うので、`http://ホスト[:ポート]` に限る(末尾の `/` は許す)。"""
    if any(char.isspace() or unicodedata.category(char) == "Cc" for char in url):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return (
        parts.scheme == "http"
        and bool(parts.hostname)
        and "@" not in parts.netloc
        and port != 0
        and parts.path in ("", "/")
        and "?" not in url
        and "#" not in url
    )


def _is_ipv6_address(value: str) -> bool:
    try:
        ipaddress.IPv6Address(value)
    except ValueError:
        return False
    return True


def _normalize_public_origin(value: str) -> str | None:
    """ブラウザの `Origin` と文字列で比べられる形にする(認証・認可設計書 9.1)。

    `api` と同じ規則。空はローカル構成で空のまま返し、受けられない値は `None`。
    """
    if not value:
        return ""
    # ASCII 以外は、小文字にすると ASCII になる文字があるので、先に弾く。
    if not value.isascii():
        return None
    match = _PUBLIC_ORIGIN.fullmatch(value.lower())
    if match is None:
        return None
    host = match["host"]
    if host.startswith("[") and not _is_ipv6_address(host[1:-1]):
        return None
    origin = f"https://{host}"
    if match["port"] is None:
        return origin
    port = int(match["port"])
    if not 1 <= port <= MAX_PORT:
        return None
    # ブラウザの `Origin` に、既定のポートは付かない。
    return origin if port == DEFAULT_HTTPS_PORT else f"{origin}:{port}"


def _is_valid_llm_base_url(url: str) -> bool:
    """Indexer と同じ規則。http/https で、認証情報・クエリ・フラグメントを含まない。"""
    # `urlsplit` はタブや改行を黙って取り除き、空のクエリ(末尾の `?`)は区別できないため、先に見る。
    if not url.isprintable() or any(char in url for char in " ?#"):
        return False
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    # 空か 64 文字以上のラベルがあるホスト名は、接続のときに符号化できない。末尾の `.` は 1 つ許す。
    labels = (parts.hostname or "").removesuffix(".").split(".")
    return (
        parts.scheme in ("http", "https")
        and all(1 <= len(label) <= 63 for label in labels)
        and "@" not in parts.netloc
        and port != 0
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LORELEY_CHAT_", extra="ignore", frozen=True)

    host: str = "127.0.0.1"
    port: int = Field(8004, ge=1, le=MAX_PORT)
    log_level: LogLevel = "INFO"
    mcp_url: str
    auth_api_url: str
    public_origin: str = ""
    enabled: bool = False
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    llm_reasoning_effort: str = ""
    llm_max_calls: int = Field(20, ge=MIN_LLM_MAX_CALLS, le=MAX_LLM_MAX_CALLS)

    @field_validator("host")
    @classmethod
    def _validate_host(cls, value: str) -> str:
        """空の値は全インターフェースでの待ち受けになるので拒否する。"""
        if not value.strip():
            raise _invalid("host_empty")
        return value

    @field_validator("mcp_url")
    @classmethod
    def _validate_mcp_url(cls, value: str) -> str:
        if not _is_valid_mcp_url(value):
            raise _invalid("url_invalid")
        return value

    @field_validator("auth_api_url")
    @classmethod
    def _validate_auth_api_url(cls, value: str) -> str:
        if not _is_valid_auth_api_url(value):
            raise _invalid("url_invalid")
        return value.removesuffix("/")

    @field_validator("public_origin")
    @classmethod
    def _validate_public_origin(cls, value: str) -> str:
        origin = _normalize_public_origin(value)
        if origin is None:
            raise _invalid("origin_invalid")
        return origin

    @model_validator(mode="after")
    def _llm_connection_is_usable_when_enabled(self) -> "Settings":
        # 無効なら LLM を呼ばないので、欠けていても不正でも起動する。
        if not self.enabled:
            return self
        if not self.llm_base_url:
            raise _invalid("llm_base_url_missing")
        if not _is_valid_llm_base_url(self.llm_base_url):
            raise _invalid("llm_base_url_invalid")
        if not self.llm_model.strip():
            raise _invalid("llm_model_missing")
        # ヘッダーにできない文字は、送信時の例外のメッセージにキーが入りうるため、起動時に拒否する。
        if not all("!" <= char <= "~" for char in self.llm_api_key.get_secret_value()):
            raise _invalid("llm_api_key_invalid")
        return self


@dataclass(frozen=True)
class LlmSettings:
    base_url: str  # 末尾の `/` はない
    api_key: str = field(repr=False)  # 空なら `Authorization` を送らない
    model: str
    reasoning_effort: str  # 空なら送らない
    max_calls: int

    @property
    def host(self) -> str:
        """送り先の表示と照合に使う、ホスト名(ポートがあれば付く)。"""
        return urlsplit(self.base_url).netloc


@dataclass(frozen=True)
class ChatConfig:
    """検証済みの設定。"""

    host: str
    port: int
    log_level: str
    mcp_url: str
    auth_api_url: str
    public_origin: str  # 正規化済み。空ならローカル構成
    llm: LlmSettings | None  # Chat が無効なら `None`


def _describe_settings_errors(error: ValidationError) -> str:
    # `str(error)` は不正な値や環境変数の辞書を出すので、`loc` と `type` だけを使う。
    errors = error.errors(include_url=False, include_context=False, include_input=False)
    return "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['type']}" for item in errors)


def load_config() -> ChatConfig:
    """環境変数を読み、検証する。違反は、値を含まない `ConfigError`。"""
    try:
        settings = Settings()
    except ValidationError as error:
        description = _describe_settings_errors(error)
    else:
        llm = None
        if settings.enabled:
            llm = LlmSettings(
                base_url=settings.llm_base_url.rstrip("/"),
                api_key=settings.llm_api_key.get_secret_value(),
                model=settings.llm_model,
                reasoning_effort=settings.llm_reasoning_effort,
                max_calls=settings.llm_max_calls,
            )
        return ChatConfig(
            host=settings.host,
            port=settings.port,
            log_level=settings.log_level,
            mcp_url=settings.mcp_url,
            auth_api_url=settings.auth_api_url,
            public_origin=settings.public_origin,
            llm=llm,
        )
    # `except` の外で送出し、元の例外(入力値を持つ)を `__context__` に連鎖させない。
    raise ConfigError(f"invalid settings: {description}")
