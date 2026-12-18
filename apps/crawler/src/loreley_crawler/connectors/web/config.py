"""`connector_config` の項目と検証(Web 設計書 3.1・3.2)。

I/O をしない(名前解決もしない)。違反は最初の 1 件だけを `config_invalid` の `ConnectorError` で
報告する。説明文は `{項目名}: {違反の種類}`(配列の要素は `項目名[添字]`)の固定文で、入力値を
含めない。Admin View が完全一致で照合するので、文言と検査の順序は契約の一部。
"""

import unicodedata
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from ipaddress import ip_address
from urllib.parse import urlsplit

from loreley_crawler.connectors.interface import ConnectorError, ErrorCategory
from loreley_crawler.connectors.web.address_guard import AddressDenied, AddressGuard, WebNet
from loreley_crawler.connectors.web.settings import WebSettings
from loreley_crawler.connectors.web.urls import (
    MAX_URL_BYTES,
    CrawlScope,
    NormalizedUrl,
    # 検査と正規化で `\` の解釈(ホストの終わりの位置)が分かれないように、同じ関数を使う。
    _replace_backslashes,
    create_scope,
    find_exclusion,
    has_credential_parameter,
    normalize_url,
)

START_URLS = "start_urls"
INCLUDE_PREFIXES = "include_prefixes"
EXCLUDE_PREFIXES = "exclude_prefixes"
LOGIN_URL_PREFIXES = "login_url_prefixes"
REQUEST_INTERVAL_SECONDS = "request_interval_seconds"
MAX_PAGES = "max_pages"
OBEY_ROBOTS = "obey_robots"

_KNOWN_ITEMS = frozenset(
    {
        START_URLS,
        INCLUDE_PREFIXES,
        EXCLUDE_PREFIXES,
        LOGIN_URL_PREFIXES,
        REQUEST_INTERVAL_SECONDS,
        MAX_PAGES,
        OBEY_ROBOTS,
    }
)

_MAX_START_URLS = 20
_MAX_INCLUDE_PREFIXES = 50
_MAX_EXCLUDE_PREFIXES = 100
_MAX_LOGIN_URL_PREFIXES = 20

_DEFAULT_REQUEST_INTERVAL_SECONDS = 1.0
_MIN_REQUEST_INTERVAL_SECONDS = 0.5
_MAX_REQUEST_INTERVAL_SECONDS = 60
_DEFAULT_MAX_PAGES = 10_000
_LARGEST_MAX_PAGES = 100_000

_NOT_A_URL = "URL の形式でない"
_TOO_MANY_BYTES = f"{MAX_URL_BYTES} バイトを超えている"

# 既定の `WebSettings` は `denied_networks` が空なので、固定の拒否範囲だけを検査する。登録時の
# 検証は、プロセスの設定(環境変数)に依存させない。
_FIXED_RANGE_GUARD = AddressGuard(WebSettings(), WebNet())


@dataclass(frozen=True)
class WebConfig:
    """検証済みの設定。URL はすべて正規化済み。

    - `include_prefixes`: 空なら、範囲の接頭辞を起点から導出する(省略と `[]` は同じ)
    - `login_url_prefixes`: ログイン画面の URL の接頭辞。範囲の外のホストでもよい
    """

    start_urls: tuple[str, ...]
    include_prefixes: tuple[str, ...]
    exclude_prefixes: tuple[str, ...]
    login_url_prefixes: tuple[str, ...]
    request_interval_seconds: float
    max_pages: int
    obey_robots: bool

    @property
    def scope(self) -> CrawlScope:
        return create_scope(
            start_urls=self.start_urls,
            include_prefixes=self.include_prefixes,
            exclude_prefixes=self.exclude_prefixes,
        )


def parse_config(connector_config: object) -> WebConfig:
    if not isinstance(connector_config, Mapping):
        raise _invalid("connector_config", "オブジェクトでない")
    for key in connector_config:
        if key not in _KNOWN_ITEMS:
            # 綴りの誤りを見逃さないための拒否。キー名は入力値なので説明文に含めない。
            raise _invalid("connector_config", "未知の項目がある")
    if START_URLS not in connector_config:
        raise _invalid(START_URLS, "必須の項目がない")

    # 引数は書いた順に評価される。この順(3.1 の表の順)が、検査の順序の契約。
    config = WebConfig(
        start_urls=_parse_start_urls(connector_config),
        include_prefixes=_parse_url_list(
            connector_config, INCLUDE_PREFIXES, _MAX_INCLUDE_PREFIXES, _parse_include_prefix
        ),
        exclude_prefixes=_parse_url_list(
            connector_config, EXCLUDE_PREFIXES, _MAX_EXCLUDE_PREFIXES, _parse_prefix
        ),
        login_url_prefixes=_parse_url_list(
            connector_config, LOGIN_URL_PREFIXES, _MAX_LOGIN_URL_PREFIXES, _parse_prefix
        ),
        request_interval_seconds=_parse_request_interval(connector_config),
        max_pages=_parse_max_pages(connector_config),
        obey_robots=_parse_obey_robots(connector_config),
    )
    # 範囲は接頭辞の項目で決まるので、起点どうしと範囲の確認は、全項目の検査の後に行う。
    _check_no_duplicates(config.start_urls)
    _check_start_urls_in_scope(config)
    return config


def _parse_start_urls(connector_config: Mapping[object, object]) -> tuple[str, ...]:
    start_urls = _parse_url_list(connector_config, START_URLS, _MAX_START_URLS, _parse_start_url)
    if not start_urls:
        raise _invalid(START_URLS, "空の配列")
    return start_urls


def _parse_url_list(
    connector_config: Mapping[object, object],
    item: str,
    max_count: int,
    parse_element: Callable[[str, str], str],
) -> tuple[str, ...]:
    """省略した項目は空の配列。要素は `parse_element(値, 項目名[添字])` が検査して正規化する。"""
    value = connector_config.get(item, [])
    if not isinstance(value, list):
        raise _invalid(item, "文字列の配列でない")
    if len(value) > max_count:
        raise _invalid(item, f"{max_count} 件を超えている")
    urls = []
    for index, element in enumerate(value):
        element_item = f"{item}[{index}]"
        if not isinstance(element, str):
            raise _invalid(element_item, "文字列でない")
        urls.append(parse_element(element, element_item))
    return tuple(urls)


def _parse_start_url(value: str, item: str) -> str:
    normalized = _parse_url(value, item)
    _check_host_is_connectable(normalized.url, item)
    _check_no_secret_parameters(value, normalized, item)
    return normalized.url


def _parse_prefix(value: str, item: str) -> str:
    normalized = _parse_url(value, item)
    # 照合は前方一致で、クエリのパラメータの順序は正規化で揃わないため、クエリは書けない。
    if "?" in value:
        raise _invalid(item, "クエリを含む")
    _check_no_secret_parameters(value, normalized, item)
    return normalized.url


def _parse_include_prefix(value: str, item: str) -> str:
    prefix = _parse_prefix(value, item)
    _check_host_is_connectable(prefix, item)
    return prefix


def _parse_url(value: str, item: str) -> NormalizedUrl:
    """URL の項目の共通の規則 1〜6 と、正規化後の長さ。

    規則 1〜5 は入力値そのものを検査し、前後の空白を除くなどの整形をしない(保存される値と
    検査した値をそろえる)。
    """
    # `surrogatepass` は、次の検査で拒否する孤立サロゲートの長さも数えられるようにする。
    num_bytes = len(value.encode("utf-8", "surrogatepass"))
    if num_bytes == 0:
        raise _invalid(item, _NOT_A_URL)
    if num_bytes > MAX_URL_BYTES:
        raise _invalid(item, _TOO_MANY_BYTES)
    if any(_is_forbidden_character(character) for character in value):
        raise _invalid(item, _NOT_A_URL)

    scheme, colon, _ = value.partition(":")
    if not colon or scheme.lower() not in {"http", "https"}:
        raise _invalid(item, "http または https でない")
    try:
        parts = urlsplit(_replace_backslashes(value))
    except ValueError:
        raise _invalid(item, _NOT_A_URL) from None
    if not parts.hostname:
        raise _invalid(item, _NOT_A_URL)
    if "@" in parts.netloc:
        raise _invalid(item, "ユーザー情報を含む")
    if "#" in value:
        raise _invalid(item, "フラグメントを含む")

    # ホストの文字とポートの規則(5)は、正規化できるか(6)の中で検査される。
    normalized = normalize_url(value)
    if normalized is None:
        raise _invalid(item, _NOT_A_URL)
    # 非 ASCII の文字は符号化で伸びる。正規化した URL は ASCII なので、文字数がバイト数。
    if len(normalized.url) > MAX_URL_BYTES:
        raise _invalid(item, _TOO_MANY_BYTES)
    return normalized


def _is_forbidden_character(character: str) -> bool:
    """空白(全角空白なども含む)・制御文字(NUL を含む)・孤立サロゲート。"""
    return character.isspace() or unicodedata.category(character) in {"Cc", "Cs"}


def _check_no_secret_parameters(value: str, normalized: NormalizedUrl, item: str) -> None:
    """設定値は入力のまま保存されるので、認証値やセッション ID を含む値は受け付けない。"""
    # 認証値は、正規化の前の値を検査する。ドットセグメントの除去は、認証値のパラメータを持つ
    # セグメントごと消すため(`/docs/a;token=x/../`)。
    if has_credential_parameter(value):
        raise _invalid(item, "秘密情報を含みうるパラメータを含む")
    if normalized.removed_session_id:
        raise _invalid(item, "セッション ID を含む")


def _check_host_is_connectable(url: str, item: str) -> None:
    """`localhost` と、固定の拒否範囲の IP リテラルを拒否する。名前は解決しない。"""
    # 末尾のドットがあっても同じホストを指す(`localhost.`)。
    host = urlsplit(url).hostname.removesuffix(".")
    if host == "localhost" or host.endswith(".localhost") or _is_denied_ip_literal(host):
        raise _invalid(item, "接続できないホスト")


def _is_denied_ip_literal(host: str) -> bool:
    try:
        ip_address(host)
    except ValueError:
        return False
    try:
        # IP リテラルは、名前解決をせずに検査される(ポートと残り時間は使われない)。
        _FIXED_RANGE_GUARD.resolve(host, 0, remaining_secs=0)
    except AddressDenied:
        return True
    return False


def _parse_request_interval(connector_config: Mapping[object, object]) -> float:
    value = connector_config.get(REQUEST_INTERVAL_SECONDS, _DEFAULT_REQUEST_INTERVAL_SECONDS)
    # `bool` は `int` の派生なので、型を厳密に比べる。
    if type(value) not in {int, float}:
        raise _invalid(REQUEST_INTERVAL_SECONDS, "数値でない")
    # NaN は比較がすべて偽になるので、範囲の検査で落ちる。
    if not _MIN_REQUEST_INTERVAL_SECONDS <= value <= _MAX_REQUEST_INTERVAL_SECONDS:
        raise _invalid(REQUEST_INTERVAL_SECONDS, "範囲外")
    return float(value)


def _parse_max_pages(connector_config: Mapping[object, object]) -> int:
    value = connector_config.get(MAX_PAGES, _DEFAULT_MAX_PAGES)
    if type(value) is not int:
        raise _invalid(MAX_PAGES, "整数でない")
    if not 1 <= value <= _LARGEST_MAX_PAGES:
        raise _invalid(MAX_PAGES, "範囲外")
    return value


def _parse_obey_robots(connector_config: Mapping[object, object]) -> bool:
    value = connector_config.get(OBEY_ROBOTS, True)
    if type(value) is not bool:
        raise _invalid(OBEY_ROBOTS, "真偽値でない")
    return value


def _check_no_duplicates(start_urls: tuple[str, ...]) -> None:
    seen: set[str] = set()
    for index, url in enumerate(start_urls):
        if url in seen:
            raise _invalid(f"{START_URLS}[{index}]", "重複している")
        seen.add(url)


def _check_start_urls_in_scope(config: WebConfig) -> None:
    scope = config.scope
    for index, url in enumerate(config.start_urls):
        if find_exclusion(url, scope) is not None:
            raise _invalid(f"{START_URLS}[{index}]", "範囲の外にある")


def _invalid(item: str, violation: str) -> ConnectorError:
    return ConnectorError.of(ErrorCategory.CONFIG_INVALID, f"{item}: {violation}")
