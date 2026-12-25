"""設定の読み込みと起動時の検証(環境変数 `LORELEY_MCP_*`。MA 6 章)。

違反は `ConfigError`。表示はフィールド名と検証の種別だけで、値は出さない(秘密を含みうる)。
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BeforeValidator, Field, ValidationError, field_validator
from pydantic_core import PydanticCustomError
from pydantic_settings import BaseSettings, SettingsConfigDict

# `ホスト`・`ホスト:ポート`・`ホスト:*` だけ。`*` を含むホストは受けない(MA 5.1)。
_HOST_WITH_PORT = r"(\[[0-9a-f:.]+\]|[a-z0-9._-]+)(:(?P<port>\*|[0-9]{1,5}))?"
HOST_PATTERN = re.compile(_HOST_WITH_PORT, re.IGNORECASE)
# Origin は前に `http(s)://` が付く。パスは受けない(MA 5.1)。
ORIGIN_PATTERN = re.compile(f"https?://{_HOST_WITH_PORT}", re.IGNORECASE)
MAX_PORT = 65_535


class ConfigError(Exception):
    """起動を続けられない設定の違反。"""


def _normalize_log_level(value: object) -> object:
    return value.upper() if isinstance(value, str) else value


LogLevel = Annotated[
    Literal["DEBUG", "INFO", "WARNING", "ERROR"], BeforeValidator(_normalize_log_level)
]


def _invalid(error_type: str) -> PydanticCustomError:
    return PydanticCustomError(error_type, "invalid setting")


def _split_comma_separated(value: str) -> tuple[str, ...]:
    if not value.strip():
        return ()
    return tuple(item.strip() for item in value.split(","))


def _is_valid_address(pattern: re.Pattern[str], value: str) -> bool:
    match = pattern.fullmatch(value)
    if match is None:
        return False
    port = match["port"]
    return port in (None, "*") or 1 <= int(port) <= MAX_PORT


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LORELEY_MCP_", extra="ignore", frozen=True)

    host: str = "127.0.0.1"
    port: int = Field(8003, ge=1, le=MAX_PORT)
    log_level: LogLevel = "INFO"
    search_api_url: str
    # カンマ区切り。リスト型にすると pydantic-settings が JSON として読むので、文字列で受ける。
    allowed_origins: str = ""
    # ループバックに加えて受け付ける Host(内部ネットワークの `chat` が使うサービス名など)。
    allowed_hosts: str = ""

    @field_validator("host")
    @classmethod
    def _validate_host(cls, value: str) -> str:
        """空の値は全インターフェースでの待ち受けになるので拒否する(認証がないため)。"""
        if not value.strip():
            raise _invalid("host_empty")
        return value

    @field_validator("search_api_url")
    @classmethod
    def _validate_search_api_url(cls, value: str) -> str:
        """固定のパスを足して使うので、`http://ホスト[:ポート]` に限る(MA 5.2)。"""
        # 空白・制御文字は urllib が黙って取り除くものがあるので、先に弾く。
        if any(char.isspace() or unicodedata.category(char) == "Cc" for char in value):
            raise _invalid("url_malformed")
        try:
            parts = urlsplit(value)
            _ = parts.port  # 範囲外・数字でないポートは、ここで `ValueError`
        except ValueError:
            raise _invalid("url_malformed") from None
        if parts.scheme != "http":
            raise _invalid("url_scheme")
        if not parts.hostname:
            raise _invalid("url_host")
        if "@" in parts.netloc:
            raise _invalid("url_userinfo")
        if parts.path not in ("", "/") or "?" in value or "#" in value:
            raise _invalid("url_path")
        return f"http://{parts.netloc}"

    @field_validator("allowed_origins")
    @classmethod
    def _validate_allowed_origins(cls, value: str) -> str:
        origins = _split_comma_separated(value)
        if not all(_is_valid_address(ORIGIN_PATTERN, origin) for origin in origins):
            raise _invalid("origin_format")
        return value

    @field_validator("allowed_hosts")
    @classmethod
    def _validate_allowed_hosts(cls, value: str) -> str:
        hosts = _split_comma_separated(value)
        if not all(_is_valid_address(HOST_PATTERN, host) for host in hosts):
            raise _invalid("host_format")
        return value


@dataclass(frozen=True)
class McpConfig:
    """検証済みの設定。"""

    host: str
    port: int
    log_level: str
    search_api_url: str
    allowed_origins: tuple[str, ...]
    allowed_hosts: tuple[str, ...]


def _describe_settings_errors(error: ValidationError) -> str:
    # `str(error)` は不正な値や環境変数の辞書を出すので、`loc` と `type` だけを使う。
    errors = error.errors(include_url=False, include_context=False, include_input=False)
    return "; ".join(f"{'.'.join(map(str, item['loc']))}: {item['type']}" for item in errors)


def load_config() -> McpConfig:
    """環境変数を読み、検証する。違反は、値を含まない `ConfigError`。"""
    try:
        settings = Settings()
    except ValidationError as error:
        description = _describe_settings_errors(error)
    else:
        return McpConfig(
            host=settings.host,
            port=settings.port,
            log_level=settings.log_level,
            search_api_url=settings.search_api_url,
            allowed_origins=_split_comma_separated(settings.allowed_origins),
            allowed_hosts=_split_comma_separated(settings.allowed_hosts),
        )
    # `except` の外で送出し、元の例外(入力値を持つ)を `__context__` に連鎖させない。
    raise ConfigError(f"invalid settings: {description}")
