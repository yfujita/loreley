"""`validate_config` の URL の項目の規則(Web 設計書 3.2。CW-P-56・59・60、CW-K-26・28)。"""

import pytest

from loreley_crawler.connectors.interface import ConnectorError
from loreley_crawler.connectors.web.config import parse_config
from loreley_crawler.connectors.web.urls import (
    Exclusion,
    create_scope,
    find_exclusion,
    normalize_url,
)
from tests.connectors.web.test_urls_parameters import (
    CREDENTIAL_NAMES,
    NORMAL_NAMES,
    SESSION_ID_NAMES,
)

ORIGIN = "https://wiki.example"
START = f"{ORIGIN}/docs/"
PREFIX_ITEMS = ["include_prefixes", "exclude_prefixes", "login_url_prefixes"]
URL_ITEMS = ["start_urls", *PREFIX_ITEMS]

NOT_A_URL = "URL の形式でない"
CREDENTIAL = "秘密情報を含みうるパラメータを含む"
SESSION_ID = "セッション ID を含む"


def config_for(item: str, url: str) -> dict[str, object]:
    """`url` を `item` の 0 番目に置く。ほかの項目は、`url` に左右されずに通る値にする。"""
    if item == "include_prefixes":
        # 指定すると起点から導出した範囲は使われないので、起点を含む接頭辞を 1 件足す。
        return {"start_urls": [START], item: [url, f"{ORIGIN}/"]}
    return {"start_urls": [START], item: [url]}


def violation(item: str, url: str) -> str | None:
    """`url` の違反の種類。受け付ければ `None`。起点の重複と範囲の確認の違反も含む。"""
    try:
        parse_config(config_for(item, url))
    except ConnectorError as error:
        prefix = f"{item}[0]: "
        assert error.message.startswith(prefix)
        return error.message.removeprefix(prefix)
    return None


@pytest.mark.parametrize("item", URL_ITEMS)
@pytest.mark.parametrize(
    "url",
    [
        "",
        f" {START}",
        f"{START} ",
        f"{START}a b",
        f"{START}\ta",
        f"{START}a\n",
        f"\r{START}",
        f"{START}　",  # 全角空白
        f"　{START}",
        f"{START} a",  # ノーブレークスペース
        f"{START}\x00",
        f"{START}\x7f",
        f"{START}\x85",
        f"{START}\ud800",
    ],
)
def test_blank_control_and_surrogate_characters_are_not_accepted(item: str, url: str) -> None:
    assert violation(item, url) == NOT_A_URL


@pytest.mark.parametrize("item", URL_ITEMS)
@pytest.mark.parametrize(
    "url", ["wiki.example/docs/", "/docs/", "ftp://wiki.example/", "file:///etc/", "http"]
)
def test_only_http_and_https_are_accepted(item: str, url: str) -> None:
    assert violation(item, url) == "http または https でない"


@pytest.mark.parametrize("item", URL_ITEMS)
@pytest.mark.parametrize(
    "url",
    [
        "https:",
        "https:docs",
        "https:/docs",
        "https://",
        "https://:443/docs/",
        "https://[::1",
        "https://[wiki.example]/",
        "https://例え.example/",  # IDN
        "https://wiki%2eexample/",
        "https://wiki.example:0/",
        "https://wiki.example:65536/",
        "https://wiki.example:abc/",
        "https://wiki.example/a/..;x=1/b",  # 5.2 の規則 6 の防御の重ね
    ],
)
def test_malformed_urls(item: str, url: str) -> None:
    assert violation(item, url) == NOT_A_URL


@pytest.mark.parametrize("item", URL_ITEMS)
@pytest.mark.parametrize("url", ["https://user@wiki.example/", "https://user:pass@wiki.example/"])
def test_user_information_is_rejected(item: str, url: str) -> None:
    assert violation(item, url) == "ユーザー情報を含む"


@pytest.mark.parametrize("item", URL_ITEMS)
@pytest.mark.parametrize("url", [f"{START}#", f"{START}#section", f"{START}?a=1#b"])
def test_fragments_are_rejected(item: str, url: str) -> None:
    assert violation(item, url) == "フラグメントを含む"


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("ftp://user@wiki.example/#a", "http または https でない"),
        ("https://user@/#a", NOT_A_URL),  # ホストがない
        ("https://user@wiki.example:0/#a", "ユーザー情報を含む"),
        ("https://wiki.example:0/#a", "フラグメントを含む"),
        ("https://wiki.example/?token=a b", NOT_A_URL),
        ("http://localhost:0/", NOT_A_URL),
    ],
)
def test_the_common_rules_are_checked_in_order(url: str, message: str) -> None:
    assert violation("start_urls", url) == message


def test_a_backslash_is_read_as_a_slash_like_a_browser() -> None:
    config = parse_config(
        {
            "start_urls": [r"https:\\wiki.example\docs\a"],
            "login_url_prefixes": [r"http://a.example\@b.example/"],
        }
    )

    assert config.start_urls == ("https://wiki.example/docs/a",)
    assert config.login_url_prefixes == ("http://a.example/@b.example/",)


@pytest.mark.parametrize("item", URL_ITEMS)
def test_the_input_length_boundary_is_2048_bytes(item: str) -> None:
    # セグメント数などの範囲の規則に当たらないように、1 つのセグメントを伸ばす。
    longest = START + "a" * (2048 - len(START))

    assert violation(item, longest) is None
    assert violation(item, longest + "a") == "2048 バイトを超えている"


@pytest.mark.parametrize("item", URL_ITEMS)
def test_the_normalized_length_is_also_limited(item: str) -> None:
    # 入力は 2,048 バイト以内でも、非 ASCII は符号化で 3 倍に伸びる。
    url = START + "あ" * 200
    assert len(url.encode()) <= 2048
    assert violation(item, url) is None

    too_long = START + "あ" * 250 + "a" * 1000
    assert len(too_long.encode()) <= 2048
    assert violation(item, too_long) == "2048 バイトを超えている"


@pytest.mark.parametrize("item", PREFIX_ITEMS)
@pytest.mark.parametrize("url", [f"{START}?", f"{START}?a=1", f"{START}?token=x&sid=y"])
def test_prefixes_cannot_have_a_query(item: str, url: str) -> None:
    assert violation(item, url) == "クエリを含む"


@pytest.mark.parametrize(
    "url",
    [
        f"{START}?PHPSESSID=abc",
        f"{START}?a=1&jsessionid=abc",
        f"{START}?Session=abc",
        f"{START}?%73id=abc",
        f"{START};jsessionid=abc",
        f"{ORIGIN}/docs;JSessionID=abc/",
        f"{START}a;x=1;%6Asessionid=abc",
        f"{START}?cftoken=x",  # 認証値の接尾辞 `token` には当たらない
        f"{START};cftoken=x",
        f"{ORIGIN}/docs/a;cftoken=x/../index.html",
        f"{ORIGIN}/docs/a;jsessionid=x/../index.html",
        f"{ORIGIN}/docs/a;jsessionid=x/%2e%2e/index.html",
    ],
)
def test_start_urls_with_a_session_id_are_rejected(url: str) -> None:
    assert violation("start_urls", url) == SESSION_ID


@pytest.mark.parametrize("item", PREFIX_ITEMS)
@pytest.mark.parametrize(
    "url",
    [
        f"{ORIGIN}/docs;jsessionid=abc/",
        f"{ORIGIN}/docs;cftoken=x/",
        f"{ORIGIN}/docs;%50HPSESSID=abc/",
        f"{ORIGIN}/docs/a;jsessionid=x/../",
    ],
)
def test_prefixes_with_a_session_id_are_rejected(item: str, url: str) -> None:
    assert violation(item, url) == SESSION_ID


@pytest.mark.parametrize(
    "url",
    [
        f"{START}?token=x",
        f"{START}?page=1&X-Amz-Signature=x",
        f"{START}?t%6Fken=x",
        # クエリは `;` でも区切る(`;` で区切るサーバに渡る認証値を見逃さない)
        f"{START}?page=1;token=x",
        f"{START}?page=1;t%6Fken=x",
        # クエリの `;` を含む部分にあるセッション ID は、除かずに認証値と同じく拒否する
        f"{START}?page=1;jsessionid=x",
        f"{START}?session=x;page=1",
        f"{START}?page=1;%6Asessionid=x",
        f"{ORIGIN}/a;password=x",
        f"{START}?token=a&jsessionid=b",  # 認証値を先に検査する
        f"{START};jsessionid=b?token=a",
        # ドットセグメントで消えるセグメントの認証値
        f"{ORIGIN}/docs/a;token=x/../index.html",
        f"{ORIGIN}/docs/a;token=x/%2e%2e/index.html",
        f"{ORIGIN}/docs/a;token=x/.%2E/index.html",
        f"{ORIGIN}/docs/a;t%6Fken=x/../",
        rf"{ORIGIN}/docs/a;token=x\..\index.html",
    ],
)
def test_start_urls_with_a_credential_are_rejected(url: str) -> None:
    assert violation("start_urls", url) == CREDENTIAL


@pytest.mark.parametrize("item", PREFIX_ITEMS)
@pytest.mark.parametrize(
    "url",
    [
        f"{ORIGIN}/docs;token=x/",
        f"{ORIGIN}/a;token=x;jsessionid=y/",
        f"{ORIGIN}/a;jsessionid=y;token=x/",
        f"{ORIGIN}/docs/a;token=x/../",
        f"{ORIGIN}/docs/a;t%6Fken=x/../",
        f"{ORIGIN}/docs/a;token=x/%2e%2e/",
    ],
)
def test_prefixes_with_a_credential_are_rejected(item: str, url: str) -> None:
    assert violation(item, url) == CREDENTIAL


@pytest.mark.parametrize("item", URL_ITEMS)
def test_a_parameter_split_by_a_backslash_is_not_a_credential(item: str) -> None:
    # `\` を `/` にすると `/a;/token=x` になり、`token=x` はパラメータではない。
    assert violation(item, rf"{START}a;\token=x") is None


@pytest.mark.parametrize("item", URL_ITEMS)
@pytest.mark.parametrize("url", [f"{START}a;key=x", f"{START}a;auth=x"])
def test_key_and_auth_are_accepted_as_path_parameters(item: str, url: str) -> None:
    assert violation(item, url) is None


@pytest.mark.parametrize("url", [f"{START}?key=DOCS", f"{START}?auth=x"])
def test_key_and_auth_are_accepted_in_the_query_of_a_start_url(url: str) -> None:
    assert violation("start_urls", url) is None


@pytest.mark.parametrize("name", CREDENTIAL_NAMES + SESSION_ID_NAMES + NORMAL_NAMES)
def test_names_are_classified_like_the_scope_of_the_crawl(name: str) -> None:
    url = f"{START}?{name}=x"
    normalized = normalize_url(url)
    scope = create_scope(start_urls=[START], include_prefixes=[], exclude_prefixes=[])
    excluded_at_run_time = find_exclusion(normalized.url, scope) is Exclusion.CREDENTIAL_PARAMETER

    expected = None
    if name in CREDENTIAL_NAMES:
        expected = CREDENTIAL
    elif name in SESSION_ID_NAMES:
        expected = SESSION_ID
    assert violation("start_urls", url) == expected
    assert excluded_at_run_time == (name in CREDENTIAL_NAMES)
    assert normalized.removed_session_id == (name in SESSION_ID_NAMES)


@pytest.mark.parametrize("item", ["start_urls", "include_prefixes"])
@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "LocalHost",
        "localhost.",
        "app.localhost",
        "127.0.0.1",
        "127.0.0.1.",
        "127.255.0.1",
        "0.0.0.0",
        "169.254.169.254",
        "100.64.0.1",
        "168.63.129.16",
        "192.0.0.192",
        "224.0.0.1",
        "255.255.255.255",
        "[::1]",
        "[::]",
        "[fe80::1]",
        "[::ffff:127.0.0.1]",
        "[fd00:ec2::254]",
    ],
)
def test_hosts_that_are_never_connected_to_are_rejected(item: str, host: str) -> None:
    assert violation(item, f"http://{host}:8080/docs/") == "接続できないホスト"


@pytest.mark.parametrize(
    "host",
    ["10.0.0.1", "172.16.0.1", "192.168.1.1", "[fd00::1]", "localhost.example", "mylocalhost"],
)
def test_private_and_ordinary_hosts_are_accepted(host: str) -> None:
    parse_config({"start_urls": [f"http://{host}/"], "include_prefixes": [f"http://{host}/"]})


@pytest.mark.parametrize("item", ["exclude_prefixes", "login_url_prefixes"])
def test_the_host_of_the_other_prefixes_is_not_checked(item: str) -> None:
    assert violation(item, "http://localhost/login") is None


@pytest.mark.parametrize(
    ("item", "url", "message"),
    [
        ("start_urls", "http://localhost/?token=x", "接続できないホスト"),
        ("start_urls", "http://localhost/?sid=x", "接続できないホスト"),
        ("include_prefixes", "http://localhost/?token=x", "クエリを含む"),
        ("include_prefixes", "http://localhost/a;token=x", CREDENTIAL),
        ("include_prefixes", "http://localhost/a;sid=x", SESSION_ID),
    ],
)
def test_the_rules_of_each_item_are_checked_in_order(item: str, url: str, message: str) -> None:
    assert violation(item, url) == message


@pytest.mark.parametrize(
    "url",
    [
        "ftp://SECRET.example/",
        "https://SECRET:SECRET@wiki.example/",
        f"{START}?token=SECRET",
        f"{START}?sid=SECRET",
        f"{ORIGIN}/SECRET.png",
    ],
)
def test_a_violation_never_echoes_the_input_value(url: str) -> None:
    with pytest.raises(ConnectorError) as exc_info:
        parse_config({"start_urls": [url]})

    assert "SECRET" not in exc_info.value.message
    assert exc_info.value.__cause__ is None
