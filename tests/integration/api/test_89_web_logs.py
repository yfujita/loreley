"""AIT-89: `web`(Nginx)のアクセスログに検索語が残らないことの確認(Issue #99)。

目的:
    社内文書の検索語は機密になりうる。`web` のアクセスログが、クエリ文字列は名指ししたパラメーターだけを
    出し、`q`・未知のパラメーター・Referer のクエリを出さないことを、実 Nginx(apps/web のビルド)で
    確かめる。`apps/web/nginx/default.conf` の `map`・`log_format` は、単体テストでは動かせない。

    確認するのはアクセスログの行(実行ごとに一意な User-Agent を含む行)だけで、エラーログは対象外
    (検索語が出る場合がある)。

参照する設計書の章:
    - api-base-design-v0.9.md の HO-93
    - ui-search-functions-v0.1.md 3.6(検索条件の URL への反映)

扱うシナリオ: AIT-89
"""

import re
import uuid
from dataclasses import dataclass
from urllib.parse import quote

import httpx
import pytest

from support import (
    LOG_APPEARANCE_POLL_INTERVAL_SECONDS,
    LOG_APPEARANCE_TIMEOUT_SECONDS,
    WEB_URL,
    ServiceLogReader,
    observed,
    poll_until,
)

RUN_ID = uuid.uuid4().hex[:10]
# ログに出てはいけない値。どこに混じっても見つかるように、他の値と重ならない文字列にする。
SECRET = f"zqsecret{RUN_ID}"
SECRET_JA = quote("社外秘の検索語")
# 検索語を含む Referer(Search View の検索結果から移動したときの形)。
REFERER_PATH = "http://127.0.0.1:8090/search/"
REFERER = f"{REFERER_PATH}?q={SECRET}{SECRET_JA}#{SECRET}"
# 名指ししたパラメーター(`default.conf` の `log_format` に並ぶ順)。
NAMED_PARAMETERS = (
    "page",
    "items_per_page",
    "sort",
    "tab",
    "source_id",
    "status",
    "rerun_of",
    "source_ids",
    "limit",
    "offset",
    "max_length",
    "size",
    "state",
    "source",
)
# 名前の区切りや値の終わりを誤る `map` があれば、検索語がログに出る並び。紛らわしいもの(`q` の値の中の
# `?名前=`、前に文字が付いた名前)を本物より前に置き、本物の後ろに `q` を置く。
BOUNDARY_QUERY = "&".join(
    [
        "q=a" + "".join(f"?{name}={SECRET}" for name in NAMED_PARAMETERS),
        *(f"x{name}={SECRET}" for name in NAMED_PARAMETERS),
        *(f"{name}=1" for name in NAMED_PARAMETERS),
        f"q={SECRET}",
    ]
)

ACCESS_LOG_LINE = re.compile(
    r'"(?P<method>\S+) (?P<path>\S+) HTTP/1\.1" (?P<status>\d{3}) \d+ '
    r'"(?P<referer>[^"]*)" "(?P<user_agent>[^"]*)" "[^"]*" '
    r"upstream_status=(?P<upstream_status>\S+) request_time=\d+\.\d+(?P<params>.*)$"
)


@dataclass(frozen=True)
class LoggedRequest:
    """`web` に送るリクエストと、そのアクセスログの行に期待する内容。"""

    name: str
    target: str  # パスとクエリ(エンコード済みで、このまま送る)
    logged_path: str
    logged_params: str  # 行の末尾に足されるパラメーター(なければ空文字)
    is_proxied: bool = False
    referer: str | None = REFERER
    logged_referer: str = REFERER_PATH


LOGGED_REQUESTS = [
    LoggedRequest(
        name="search-api",
        target=(
            f"/api/search/v1/documents?q={SECRET}&source_ids=it-a&source_ids=it-b"
            f"&limit=5&offset=0&debug={SECRET}"
        ),
        logged_path="/api/search/v1/documents",
        logged_params=" source_ids=it-a&source_ids=it-b limit=5 offset=0",
        is_proxied=True,
    ),
    LoggedRequest(
        name="search-api-japanese-keyword",
        target=f"/api/search/v1/documents?q={SECRET_JA}",
        logged_path="/api/search/v1/documents",
        logged_params="",
        is_proxied=True,
    ),
    LoggedRequest(
        name="search-api-content",
        target=(
            f"/api/search/v1/documents/{'0' * 64}"
            f"?offset=0&max_length=100&xpage={SECRET}&sources={SECRET}"
        ),
        logged_path=f"/api/search/v1/documents/{'0' * 64}",
        logged_params=" offset=0 max_length=100",
        is_proxied=True,
    ),
    LoggedRequest(
        name="admin-api",
        target=(
            "/api/admin/v1/jobs?source_id=it-a&status=running&page=1&items_per_page=20"
            "&sort=-queued_at"
        ),
        logged_path="/api/admin/v1/jobs",
        logged_params=" page=1 items_per_page=20 sort=-queued_at source_id=it-a status=running",
        is_proxied=True,
    ),
    # `try_files` で index.html へ内部リダイレクトするパス。
    LoggedRequest(
        name="admin-view",
        target=(
            f"/admin/documents?q={SECRET_JA}&source=it-a&tab=extract-failed&page=2&rerun_of=job-1"
            "&size=50&state=yellow,green"
        ),
        logged_path="/admin/documents",
        logged_params=(
            " page=2 tab=extract-failed rerun_of=job-1 size=50 state=yellow,green source=it-a"
        ),
    ),
    LoggedRequest(
        name="search-view",
        target=f"/search/?q={SECRET}&source=it-a&source=it-b&page=3",
        logged_path="/search/",
        logged_params=" page=3 source=it-a&source=it-b",
    ),
    # 値の中の `?` はエンコードされずに届きうる。その後ろをパラメーターと誤認すると、検索語が出る。
    LoggedRequest(
        name="search-view-question-mark-in-keyword",
        target=f"/search/?q=why?source={SECRET}&page=2",
        logged_path="/search/",
        logged_params=" page=2",
    ),
    LoggedRequest(
        name="without-referer",
        target="/search/?page=2",
        logged_path="/search/",
        logged_params=" page=2",
        referer=None,
        logged_referer="-",
    ),
    LoggedRequest(
        name="referer-with-fragment-only",
        target="/search/?page=2",
        logged_path="/search/",
        logged_params=" page=2",
        referer=f"{REFERER_PATH}#{SECRET}",
    ),
    LoggedRequest(
        name="parameter-name-boundaries",
        target=f"/search/?{BOUNDARY_QUERY}",
        logged_path="/search/",
        logged_params="".join(f" {name}=1" for name in NAMED_PARAMETERS),
    ),
    # 専用の location を持つパス(リダイレクト)。
    LoggedRequest(name="root", target=f"/?q={SECRET}", logged_path="/", logged_params=""),
    LoggedRequest(
        name="admin-without-slash",
        target=f"/admin?q={SECRET}",
        logged_path="/admin",
        logged_params="",
    ),
]


@pytest.mark.parametrize("request_case", LOGGED_REQUESTS, ids=lambda case: case.name)
def test_access_log_records_only_the_named_query_parameters(request_case: LoggedRequest) -> None:
    """【何を確認するか】
    `web` のアクセスログの行に、名指ししたパラメーターだけが出て、`q`(日本語を含む)・未知の
    パラメーター・Referer のクエリとフラグメントが出ないこと。

    【前提と手順】
    前提: compose で起動した実 `web`(127.0.0.1:8090)。手順: 一意な User-Agent と、検索語を含む
    Referer を付けて(ケースによっては付けず、またはフラグメントだけを付けて)1 回 GET し、`docker compose logs web` にその User-Agent の行が現れるまで待つ。

    【期待する結果とその根拠(設計書の章)】
    行はちょうど 1 件。パスはクエリなし(`/admin/` の内部リダイレクトでも元のパス)。末尾には指定した
    名指しのパラメーターだけが並び、指定のないものは何も出ない。Referer はパスまで(なければ `-`)(HO-93)。
    ステータスは応答と一致し、`api` へ中継したものは `upstream_status` も出る。
    `/search/` は配信の追加前なので、ステータスは問わない。

    【単体テストでは確認できず実機で確認する点】
    実 Nginx の `map`・内部リダイレクトと、コンテナの標準出力に出る実際の行。
    """
    user_agent = f"loreley-it-{RUN_ID}-{request_case.name}"
    headers = {"User-Agent": user_agent}
    if request_case.referer is not None:
        headers["Referer"] = request_case.referer
    response = httpx.get(f"{WEB_URL}{request_case.target}", headers=headers, timeout=30.0)
    # クライアントがエンコードし直すと、確かめたい形で届かず、空振りで成功しうる。
    assert response.request.url.raw_path.decode() == request_case.target

    logs = ServiceLogReader("web")
    quoted_user_agent = f'"{user_agent}"'
    lines = poll_until(
        lambda: [line for line in logs.lines() if quoted_user_agent in line],
        bool,
        timeout_secs=LOG_APPEARANCE_TIMEOUT_SECONDS,
        poll_interval_secs=LOG_APPEARANCE_POLL_INTERVAL_SECONDS,
        what=f"the access log line of {request_case.name}",
    )

    assert len(lines) == 1, f"one request must be logged as one line: {lines}"
    (line,) = lines
    observed(f"web access log ({request_case.name})", line)
    assert SECRET not in line, f"the search keyword must not be logged: {line}"
    assert SECRET_JA.lower() not in line.lower(), f"the keyword must not be logged: {line}"

    logged = ACCESS_LOG_LINE.search(line)
    assert logged is not None, f"unexpected access log format: {line}"
    assert logged["method"] == "GET", line
    assert logged["path"] == request_case.logged_path, line
    assert logged["params"] == request_case.logged_params, line
    assert logged["referer"] == request_case.logged_referer, line
    assert logged["status"] == str(response.status_code), line
    expected_upstream_status = str(response.status_code) if request_case.is_proxied else "-"
    assert logged["upstream_status"] == expected_upstream_status, line
