"""URL の正規化・範囲の判定・パラメータの名前の分類(Web 設計書 4.1・5章・6.2・6.5・10.1)。

正規化した URL は `external_id` になるので、規則を変えると既存の文書は削除と追加になる。
規則や名前の一覧を変えるには、設計書の改版と `URL_RULE_VERSION` の扱いの判断が要る。

後続の処理は、正規化した URL だけを範囲の照合・接続先の検査・接続に使う。正規化した URL には
`\\`・ユーザー情報・ASCII 以外のホストがないので、`urlsplit` での分解は 1 通りになる。
"""

import ipaddress
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from urllib.parse import unquote, urlsplit, urlunsplit

URL_RULE_VERSION = 1

MAX_URL_BYTES = 2048

_MAX_PATH_SEGMENTS = 32
_REPEATED_SEGMENT_LIMIT = 4

_DEFAULT_PORTS = {"http": 80, "https": 443}
# `<base href>` がこの scheme なら、ブラウザはページの URL を基準にする(HTML の仕様)。
_IGNORED_BASE_SCHEMES = frozenset({"data", "javascript"})

_ASCII_WHITESPACE = "".join(map(chr, range(0x21)))
_TAB_AND_NEWLINES = str.maketrans("", "", "\t\n\r")
_BEFORE_QUERY_OR_FRAGMENT = re.compile(r"[^?#]*")

# `%` や `;` などを含むホストは、接続先の検査と接続で解釈が分かれうるので、名前に使える文字に絞る。
_HOST_NAME = re.compile(r"[A-Za-z0-9._-]+")
_PORT = re.compile(r"0*([0-9]{1,5})")

_PERCENT = re.compile(r"%([0-9A-Fa-f]{2})?")
_UNRESERVED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")
# 印字できる ASCII 以外(空白・制御文字・非 ASCII)と、URL にそのまま書けない記号。
_UNSAFE_CHARACTER = re.compile(r'[^\x21-\x7e]|["<>^`{|}]')

_SESSION_ID_NAMES = frozenset(
    {
        "jsessionid",
        "phpsessid",
        "sid",
        "sessionid",
        "session_id",
        "session",
        "cfid",
        "cftoken",
    }
)
# `key`・`auth` は入れない(ページの識別に使うサイトがある。確定。CW-K-26)。
_CREDENTIAL_NAMES = frozenset(
    {
        "access_token",
        "api_key",
        "apikey",
        "authorization",
        "code_verifier",
        "credential",
        "credentials",
        "id_token",
        "passwd",
        "password",
        "pwd",
        "refresh_token",
        "secret",
        "sig",
        "signature",
        "ticket",
        "token",
    }
)
_CREDENTIAL_PREFIXES = ("x-amz-", "x-goog-")
_CREDENTIAL_SUFFIXES = ("token", "_key", "-key", "secret", "password")

_EXCLUDED_EXTENSIONS = frozenset(
    {
        # 画像
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".svg",
        ".webp",
        ".ico",
        ".bmp",
        ".tif",
        ".tiff",
        # スタイル・スクリプト
        ".css",
        ".js",
        ".mjs",
        ".map",
        # フォント
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".eot",
        # 圧縮・実行形式
        ".zip",
        ".gz",
        ".tgz",
        ".tar",
        ".7z",
        ".rar",
        ".exe",
        ".dmg",
        ".iso",
        ".jar",
        # 動画・音声
        ".mp4",
        ".mov",
        ".avi",
        ".webm",
        ".mp3",
        ".wav",
        ".ogg",
    }
)


@dataclass(frozen=True)
class NormalizedUrl:
    url: str
    # 設定値はセッション ID を除いた形で受け付けないので、除いたことを呼び出し側に知らせる。
    removed_session_id: bool


class ParameterKind(Enum):
    SESSION_ID = "session_id"
    CREDENTIAL = "credential"
    NORMAL = "normal"


class Exclusion(Enum):
    """範囲外の理由。定義の順に判定し、最初に当たったものを返す。"""

    NOT_INCLUDED = "not_included"
    EXCLUDED_PREFIX = "excluded_prefix"
    CREDENTIAL_PARAMETER = "credential_parameter"
    URL_TOO_LONG = "url_too_long"
    TOO_MANY_SEGMENTS = "too_many_segments"
    REPEATED_SEGMENT = "repeated_segment"
    EXTENSION = "extension"


@dataclass(frozen=True)
class CrawlScope:
    """範囲(4.1)。URL はすべて正規化済み。`create_scope` で作る。"""

    include_prefixes: tuple[str, ...]
    exclude_prefixes: tuple[str, ...]
    # 接頭辞を導出したときは、接頭辞に当たらない起点(`/docs` に対する `/docs/`)も範囲に含める。
    start_urls_in_scope: frozenset[str]


@dataclass(frozen=True)
class LinkBase:
    """HTML 1 ページのリンクを解決する基準。`link_base_of` で作る。"""

    # None なら、相対参照(空・フラグメントだけの参照を含む)は対象外。
    url: str | None
    # `url` が None のときに `//host/x` の形を解決する scheme。空なら、この形も対象外。
    network_path_scheme: str = ""

    def resolve(self, reference: str) -> NormalizedUrl | None:
        if self.url is not None:
            return normalize_link(self.url, reference)
        target = _clean_reference(reference)
        if self.network_path_scheme and target.startswith("//"):
            target = f"{self.network_path_scheme}:{target}"
        # scheme のない相対参照は、`normalize_url` が対象外にする。
        return normalize_url(target)


def normalize_url(url: str) -> NormalizedUrl | None:
    """絶対 URL を正規化する(5.2)。対象にできない URL は `None`。

    設定値と、正規化済みの URL に使う。空白の扱い(規則 1 の前段)は持たない。設定値は空白を含むと
    違反なので呼び出し側が先に検査し、実行時に得た URL は `normalize_link` を使う。
    """
    try:
        parts = urlsplit(replace_backslashes(url))
    except ValueError:
        return None
    if parts.scheme not in _DEFAULT_PORTS:
        return None
    authority = _normalize_authority(parts.scheme, parts.netloc)
    if authority is None:
        return None
    try:
        path, removed_from_path = _normalize_path(parts.path)
        query, removed_from_query = _normalize_query(parts.query)
    except UnicodeEncodeError:  # 孤立サロゲート
        return None
    # 防御の重ね(5.2 の規則 1・6)。`..;x=1` は、パラメータを無視して `..` と解釈するサーバがある。
    if "\\" in path or _has_dot_segment_before_parameters(path):
        return None
    query_part = f"?{query}" if query else ""
    return NormalizedUrl(
        url=f"{parts.scheme}://{authority}{path}{query_part}",
        removed_session_id=removed_from_path or removed_from_query,
    )


def normalize_link(base_url: str, reference: str) -> NormalizedUrl | None:
    """実行時に得た URL(リンク・`<base href>`・`Location`)を、解決して正規化する。

    `base_url` は正規化済みの URL。`reference` は絶対でも相対でもよい。
    """
    try:
        resolved = _resolve_reference(base_url, _clean_reference(reference))
    except ValueError:
        return None
    return normalize_url(resolved)


def link_base_of(page_url: str, base_href: str | None) -> LinkBase:
    """`<base href>` を反映した、リンクの基準。`page_url` は正規化済みの URL。

    URL として解釈できない `<base href>` は、ブラウザと同じく無視してページの URL を基準にする。
    解釈できるが対象にできない URL(`ftp:`、非 ASCII のホストなど)の相対参照は、ブラウザでは
    ページと別の場所を指すので、ページの URL で解決しない(無関係な文書を取り込まないため)。
    """
    page_base = LinkBase(page_url)
    if base_href is None:
        return page_base
    normalized = normalize_link(page_url, base_href)
    if normalized is not None:
        return LinkBase(normalized.url)
    try:
        parts = urlsplit(_resolve_reference(page_url, _clean_reference(base_href)))
        _ = parts.port  # 数値でない・範囲外なら ValueError
    except ValueError:
        return page_base
    if parts.scheme in _IGNORED_BASE_SCHEMES:
        return page_base
    if parts.scheme not in _DEFAULT_PORTS:
        return LinkBase(url=None)
    host = parts.hostname
    if not host or any(character.isspace() for character in host):
        return page_base
    return LinkBase(url=None, network_path_scheme=parts.scheme)


def classify_parameter_name(name: str) -> ParameterKind:
    """`name` はパーセント符号化を戻した名前。セッション ID の判定を先にする(`cftoken` など)。"""
    lowered = name.lower()
    if lowered in _SESSION_ID_NAMES:
        return ParameterKind.SESSION_ID
    if (
        lowered in _CREDENTIAL_NAMES
        or lowered.startswith(_CREDENTIAL_PREFIXES)
        or lowered.endswith(_CREDENTIAL_SUFFIXES)
    ):
        return ParameterKind.CREDENTIAL
    return ParameterKind.NORMAL


def extract_parameter_names(url: str) -> list[str]:
    """パスのパラメータ(`;名前=値`)とクエリの名前を、何も除かずに抽出する(3.2 の手順 3)。

    ドットセグメントで消えるセグメントのパラメータも含む。クエリは `&` に加えて `;` でも区切る。
    `;` で区切るサーバに渡る認証値を見逃さないためで、正規化(識別子)は `&` だけで区切る。
    `url` は `normalize_url` が受け付けるものを渡す(ホストが壊れた値は `ValueError` になりうる)。
    """
    parts = urlsplit(replace_backslashes(url))
    parameters = [
        parameter for segment in parts.path.split("/") for parameter in _split_segment(segment)[1]
    ]
    parameters += [piece for part in _split_query(parts.query) for piece in part.split(";")]
    return [_parameter_name(parameter) for parameter in parameters if parameter]


def has_credential_parameter(url: str) -> bool:
    """認証値を含みうるので、要求も保存もしない URL か(10.1)。

    認証値のパラメータに加えて、クエリの `;` を含む部分にあるセッション ID も当たる。`;` が区切りか
    どうかはサーバによるので、除くと別のパラメータまで消えうるし、残すと索引とジョブ記録に残る。

    設定値の検査には入力値そのものを、実行時の範囲の判定には正規化した URL を渡す。
    """
    has_credential_name = any(
        classify_parameter_name(name) is ParameterKind.CREDENTIAL
        for name in extract_parameter_names(url)
    )
    return has_credential_name or _has_session_id_beside_semicolon(url)


def derive_default_prefix(start_url: str) -> str:
    """正規化した起点 URL から、既定の接頭辞を作る(4.1)。"""
    parts = urlsplit(start_url)
    directory, _, last_segment = parts.path.rpartition("/")
    if "." in last_segment:  # ファイルとみなす
        path = f"{directory}/"
    elif last_segment:  # ディレクトリとみなす(範囲が狭くなる側に倒す)
        path = f"{parts.path}/"
    else:
        path = parts.path
    return f"{parts.scheme}://{parts.netloc}{path}"


def create_scope(
    *,
    start_urls: Sequence[str],
    include_prefixes: Sequence[str],
    exclude_prefixes: Sequence[str],
) -> CrawlScope:
    """引数はすべて正規化済みの URL。`include_prefixes` が空なら、起点から導出する。"""
    if include_prefixes:
        return CrawlScope(tuple(include_prefixes), tuple(exclude_prefixes), frozenset())
    return CrawlScope(
        include_prefixes=tuple(derive_default_prefix(url) for url in start_urls),
        exclude_prefixes=tuple(exclude_prefixes),
        start_urls_in_scope=frozenset(start_urls),
    )


def find_exclusion(url: str, scope: CrawlScope) -> Exclusion | None:
    """正規化した URL が範囲外なら、その理由を返す。`None` は範囲内。"""
    if url not in scope.start_urls_in_scope and not url.startswith(scope.include_prefixes):
        return Exclusion.NOT_INCLUDED
    if url.startswith(scope.exclude_prefixes):
        return Exclusion.EXCLUDED_PREFIX
    if has_credential_parameter(url):
        return Exclusion.CREDENTIAL_PARAMETER
    # 正規化した URL は ASCII なので、文字数がバイト数になる。
    if len(url) > MAX_URL_BYTES:
        return Exclusion.URL_TOO_LONG
    path = urlsplit(url).path
    # 末尾の `/` や `//` による空のセグメントは数えない。
    segments = [segment for segment in path.split("/") if segment]
    if len(segments) > _MAX_PATH_SEGMENTS:
        return Exclusion.TOO_MANY_SEGMENTS
    if _has_repeated_segment(segments):
        return Exclusion.REPEATED_SEGMENT
    if _has_excluded_extension(path):
        return Exclusion.EXTENSION
    return None


def replace_backslashes(url: str) -> str:
    """最初の `?`・`#` より前の `\\` を `/` にする(ブラウザ(WHATWG URL)と同じ解釈。CW-K-28)。"""
    head_end = _BEFORE_QUERY_OR_FRAGMENT.match(url).end()
    return url[:head_end].replace("\\", "/") + url[head_end:]


def _clean_reference(reference: str) -> str:
    """ブラウザと同じく、前後の空白・制御文字と途中のタブ・改行を除き、`\\` を `/` として読む。"""
    return replace_backslashes(reference.strip(_ASCII_WHITESPACE).translate(_TAB_AND_NEWLINES))


def _resolve_reference(base_url: str, reference: str) -> str:
    """RFC 3986 5.2.2 の解決。ドットセグメントは除かない。

    `urljoin` を使わないのは、解決の中でドットセグメント(`a/..;x=1` も含む)を除き、相対参照の
    `//` をまとめてしまうため。正規化の規則の順序(5.2 の規則 6)が崩れ、ブラウザと違う URL になる。
    """
    base = urlsplit(base_url)
    target = urlsplit(reference)
    if target.scheme and target.scheme != base.scheme:
        return reference
    if target.netloc:
        return urlunsplit((base.scheme, target.netloc, target.path, target.query, ""))
    path = target.path
    query = target.query
    if not path:
        path = base.path
        has_own_query = "?" in reference.partition("#")[0]
        query = target.query if has_own_query else base.query
    elif not path.startswith("/"):
        path = f"{base.path.rpartition('/')[0]}/{path}"
    return urlunsplit((base.scheme, base.netloc, path, query, ""))


def _normalize_authority(scheme: str, netloc: str) -> str | None:
    """`ホスト[:ポート]` を正規化する(規則 3〜5)。"""
    if "@" in netloc:
        return None
    if netloc.startswith("["):
        address, bracket, rest = netloc[1:].partition("]")
        if not bracket or not _is_ipv6_address(address) or (rest and not rest.startswith(":")):
            return None
        host = f"[{address}]"
        port = rest[1:]
    else:
        host, _, port = netloc.partition(":")
        if not _HOST_NAME.fullmatch(host):
            return None
    if not port:
        return host.lower()
    port_match = _PORT.fullmatch(port)
    if port_match is None:
        return None
    port_number = int(port_match[1])
    if not 1 <= port_number <= 65535:
        return None
    if port_number == _DEFAULT_PORTS[scheme]:
        return host.lower()
    return f"{host.lower()}:{port_number}"


def _is_ipv6_address(address: str) -> bool:
    if "%" in address:  # ゾーン ID は受け付けない
        return False
    try:
        ipaddress.IPv6Address(address)
    except ValueError:
        return False
    return True


def _split_segment(segment: str) -> tuple[str, list[str]]:
    name, *parameters = segment.split(";")
    return name, parameters


def _split_query(query: str) -> list[str]:
    return query.split("&")


def _parameter_name(parameter: str) -> str:
    return unquote(parameter.partition("=")[0])


def _is_session_id_parameter(parameter: str) -> bool:
    return classify_parameter_name(_parameter_name(parameter)) is ParameterKind.SESSION_ID


def _has_session_id_beside_semicolon(url: str) -> bool:
    query = urlsplit(replace_backslashes(url)).query
    return any(
        _is_session_id_parameter(piece)
        for part in _split_query(query)
        if ";" in part
        for piece in part.split(";")
    )


def _normalize_path(path: str) -> tuple[str, bool]:
    """規則 6。戻り値は、正規化したパスと、セッション ID を除いたかどうか。

    順序も規則の一部。セッション ID の除去と符号化の正規化で現れる `..`(`%2e%2e`、
    `..;jsessionid=x`)を、ドットセグメントの除去より後に残すと、範囲を迂回できてしまう。
    """
    removed_session_id = False
    segments = []
    for segment in path.split("/"):
        name, parameters = _split_segment(segment)
        kept = [parameter for parameter in parameters if not _is_session_id_parameter(parameter)]
        removed_session_id |= len(kept) != len(parameters)
        segments.append(";".join([name, *kept]))
    path = _normalize_percent_encoding("/".join(segments))
    path = _remove_dot_segments(path)
    return _encode_unsafe_characters(path), removed_session_id


def _normalize_query(query: str) -> tuple[str, bool]:
    """規則 7。戻り値は、正規化したクエリと、セッション ID を除いたかどうか。

    `;` を含む部分は除かない(該当する URL は `has_credential_parameter` が範囲外にする)。
    """
    parameters = _split_query(query)
    kept = [
        parameter
        for parameter in parameters
        if ";" in parameter or not _is_session_id_parameter(parameter)
    ]
    normalized = _encode_unsafe_characters(_normalize_percent_encoding("&".join(kept)))
    # 共通処理は `external_id` の `\` を `/` にするので、残すと `url` と食い違い、衝突しうる。
    return normalized.replace("\\", "%5C"), len(kept) != len(parameters)


def _normalize_percent_encoding(component: str) -> str:
    """非予約文字の符号化を戻し、残りの 16 進を大文字にする。

    符号化になっていない `%` は `%25` にする。そのまま残すと、`%%32%65` のような並びが次の正規化で
    `%2e`(ドットセグメント)に変わり、冪等でなくなる。
    """

    def normalize(match: re.Match[str]) -> str:
        hex_digits = match[1]
        if hex_digits is None:
            return "%25"
        character = chr(int(hex_digits, 16))
        return character if character in _UNRESERVED else f"%{hex_digits.upper()}"

    return _PERCENT.sub(normalize, component)


def _remove_dot_segments(path: str) -> str:
    """RFC 3986 5.2.4(`/` で始まるパスと、空のパス用)。結果は `/` で始まる。"""
    segments = path.split("/")[1:]
    kept: list[str] = []
    for index, segment in enumerate(segments):
        if segment not in {".", ".."}:
            kept.append(segment)
            continue
        if segment == ".." and kept:
            kept.pop()
        if index == len(segments) - 1:
            kept.append("")  # `/a/b/..` は `/a/`(末尾の `/` が残る)
    return "/" + "/".join(kept)


def _encode_unsafe_characters(component: str) -> str:
    return _UNSAFE_CHARACTER.sub(
        lambda match: "".join(f"%{byte:02X}" for byte in match[0].encode("utf-8")), component
    )


def _has_dot_segment_before_parameters(path: str) -> bool:
    return any(_split_segment(segment)[0] in {".", ".."} for segment in path.split("/"))


def _has_repeated_segment(segments: Iterable[str]) -> bool:
    return any(count >= _REPEATED_SEGMENT_LIMIT for count in Counter(segments).values())


def _has_excluded_extension(path: str) -> bool:
    _, dot, extension = path.rpartition("/")[2].rpartition(".")
    return f"{dot}{extension}".lower() in _EXCLUDED_EXTENSIONS
