"""セッション ID・認証値の名前の分類と、パラメータの抽出(Web 設計書 3.2 の手順 3・10.1)。"""

import pytest

from loreley_crawler.connectors.web.urls import (
    Exclusion,
    NormalizedUrl,
    ParameterKind,
    classify_parameter_name,
    create_scope,
    extract_parameter_names,
    find_exclusion,
    has_credential_parameter,
    normalize_url,
)

SESSION_ID_NAMES = [
    "jsessionid",
    "phpsessid",
    "sid",
    "sessionid",
    "session_id",
    "session",
    "cfid",
    "cftoken",  # 認証値の接尾辞 `token` より先に当たる
    "JSESSIONID",
    "PHPSESSID",
    "Sid",
]
CREDENTIAL_NAMES = [
    # 完全一致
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
    "Token",
    "PASSWORD",
    # 接頭辞
    "x-amz-signature",
    "X-Amz-Date",
    "x-goog-algorithm",
    # 接尾辞
    "csrf_token",
    "authToken",
    "x_key",
    "sort_key",
    "private-key",
    "client_secret",
    "userPassword",
]
NORMAL_NAMES = [
    "key",
    "auth",
    "page",
    "tokens",
    "monkey",
    "signed",
    "session_name",
    "amz-x",
    "",
]
NAME_VECTORS = (
    [(name, ParameterKind.SESSION_ID) for name in SESSION_ID_NAMES]
    + [(name, ParameterKind.CREDENTIAL) for name in CREDENTIAL_NAMES]
    + [(name, ParameterKind.NORMAL) for name in NORMAL_NAMES]
)

DOCS = "https://wiki.example/docs/"
SCOPE = create_scope(start_urls=[DOCS], include_prefixes=[], exclude_prefixes=[])


@pytest.mark.parametrize(("name", "kind"), NAME_VECTORS)
def test_classify_parameter_name(name: str, kind: ParameterKind) -> None:
    assert classify_parameter_name(name) is kind


@pytest.mark.parametrize(("name", "kind"), [vector for vector in NAME_VECTORS if vector[0]])
@pytest.mark.parametrize(
    "template",
    ["https://wiki.example/docs/p?a=1&{}=x", "https://wiki.example/docs/a;{}=x/p"],
    ids=["query", "path"],
)
def test_range_and_config_checks_use_the_same_classification(
    template: str, name: str, kind: ParameterKind
) -> None:
    raw_url = template.format(name)
    normalized = normalize_url(raw_url)
    assert normalized is not None

    is_credential = kind is ParameterKind.CREDENTIAL
    assert has_credential_parameter(raw_url) is is_credential
    expected_exclusion = Exclusion.CREDENTIAL_PARAMETER if is_credential else None
    assert find_exclusion(normalized.url, SCOPE) is expected_exclusion
    assert normalized.removed_session_id is (kind is ParameterKind.SESSION_ID)


@pytest.mark.parametrize(
    ("url", "names"),
    [
        ("https://wiki.example/docs/a;token=x/../index.html", ["token"]),
        ("https://wiki.example/docs/a;token=x/../", ["token"]),
        ("https://wiki.example/docs/a;token=x/%2e%2e/index.html", ["token"]),
        ("https://wiki.example/docs/a;t%6Fken=x/../", ["token"]),
        ("https://wiki.example/docs/a;cftoken=x/../index.html", ["cftoken"]),
        ("https://wiki.example/docs/a;jsessionid=x/../index.html", ["jsessionid"]),
        ("https://wiki.example/a;v=1;w/b;x=2?q=1&r&&s=%3D", ["v", "w", "x", "q", "r", "s"]),
        ("https://wiki.example/docs/", []),
        ("https://wiki.example\\docs;token=x\\a", ["token"]),
        ("https://wiki.example/a?q=x\\;token=y", ["q", "token"]),
        ("https://wiki.example/a#;token=y", []),
    ],
)
def test_extract_parameter_names_before_anything_is_removed(url: str, names: list[str]) -> None:
    assert extract_parameter_names(url) == names


@pytest.mark.parametrize(
    "url",
    [
        "https://wiki.example/docs/a;token=x/../index.html",
        "https://wiki.example/docs/a;t%6Fken=x/../",
        "https://wiki.example/docs/index.html?token=a&jsessionid=b",
        "https://wiki.example/a;token=x;jsessionid=y/",
    ],
)
def test_credential_is_found_in_the_raw_value(url: str) -> None:
    assert has_credential_parameter(url)


@pytest.mark.parametrize(
    "url",
    [
        # `\` を置き換えると `/a;/token=x` になり、パラメータではなくなる。
        "https://wiki.example/a;\\token=x",
        "https://wiki.example/docs/?cftoken=x",
        "https://wiki.example/docs/;cftoken=x",
        "https://wiki.example/docs/;key=x",
        "https://wiki.example/docs/;auth=x",
        "https://wiki.example/docs/?key=x&auth=y",
        "https://wiki.example/share/token/file",
    ],
)
def test_value_without_credential_parameter(url: str) -> None:
    assert not has_credential_parameter(url)


def test_credential_removed_by_dot_segments_is_in_range_at_runtime() -> None:
    normalized = normalize_url("https://wiki.example/docs/a;token=x/../index.html")

    assert normalized is not None
    assert normalized.url == "https://wiki.example/docs/index.html"
    assert find_exclusion(normalized.url, SCOPE) is None


@pytest.mark.parametrize(
    "url",
    [
        "https://wiki.example/x?page=1;token=secret",
        "https://wiki.example/x?page=1&a=2;X-Amz-Signature=secret",
    ],
)
def test_a_semicolon_in_the_query_separates_parameters_only_for_the_credential_check(
    url: str,
) -> None:
    normalized = normalize_url(url)

    assert has_credential_parameter(url)
    assert normalized is not None
    assert normalized.url == url  # 正規化(識別子)は変えない
    assert has_credential_parameter(normalized.url)


@pytest.mark.parametrize(
    "url",
    [
        "https://wiki.example/x?page=1;key=a",  # `key` は認証値に含めない(CW-K-26)
        "https://wiki.example/x?q=a%3Btoken=b",  # 符号化した `;` は区切りではない
    ],
)
def test_a_semicolon_in_the_query_does_not_make_every_value_a_credential(url: str) -> None:
    assert not has_credential_parameter(url)


@pytest.mark.parametrize(
    ("url", "normalized_url"),
    [
        (f"{DOCS}x?a=1;jsessionid=v", f"{DOCS}x?a=1;jsessionid=v"),
        (f"{DOCS}x?session=v;a=1", f"{DOCS}x?session=v;a=1"),
        (f"{DOCS}x?jsessionid=v;", f"{DOCS}x?jsessionid=v;"),
        (f"{DOCS}x?a=1;%6Asessionid=v", f"{DOCS}x?a=1;jsessionid=v"),
        (f"{DOCS}x?a=1;PHPSESSID=v&b=2", f"{DOCS}x?a=1;PHPSESSID=v&b=2"),
        (f"{DOCS}x?a=1;sid", f"{DOCS}x?a=1;sid"),
    ],
)
def test_a_session_id_beside_a_semicolon_is_kept_and_takes_the_url_out_of_scope(
    url: str, normalized_url: str
) -> None:
    normalized = normalize_url(url)

    assert normalized == NormalizedUrl(normalized_url, removed_session_id=False)
    assert has_credential_parameter(url)
    assert find_exclusion(normalized.url, SCOPE) is Exclusion.CREDENTIAL_PARAMETER


@pytest.mark.parametrize(
    ("url", "normalized_url"),
    [
        (f"{DOCS}x?a=1;b=2", f"{DOCS}x?a=1;b=2"),
        # `&` だけで区切られたセッション ID は、`;` を含む部分があっても除く。
        (f"{DOCS}x?a;b=1&jsessionid=v", f"{DOCS}x?a;b=1"),
        # 符号化した `;` は区切りではない。
        (f"{DOCS}x?q=a%3Bsid=v", f"{DOCS}x?q=a%3Bsid=v"),
    ],
)
def test_other_semicolons_in_the_query_stay_in_scope(url: str, normalized_url: str) -> None:
    normalized = normalize_url(url)

    assert normalized is not None
    assert normalized.url == normalized_url
    assert find_exclusion(normalized.url, SCOPE) is None
