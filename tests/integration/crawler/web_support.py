"""Web Connector の結合テストの共通部品(テスト用の HTTP サーバの操作と、Web のソースの登録)。

巡回先は `web-site/server.py`。テストは、自分の `source_id` の下(`http://web-site/<source_id>/`)に
ページを定義し、サーバが受けた要求の記録で「何に通信したか」を確かめる。ほかのテストの定義・記録とは
`source_id` で分かれる(robots.txt だけはホストの単位なので、使うテストが毎回定義する)。
"""

import base64
import os
import subprocess
from typing import Any

import httpx

from support import (
    EXPIRED_AGE,
    MIN_DELETE_COUNT,
    RATIO_THRESHOLD,
    SEARCH_INDEX,
    TTL_SECONDS,
    CrawlerApi,
    OpenSearchProbe,
    expect_json,
    start_job_ok,
    utc_now,
    wait_for_job,
    wait_for_lock_released,
)

# テストがページを定義するための接続先(ホストの 127.0.0.1)。Crawler はコンテナ間の名前で接続する。
WEB_SITE_CONTROL_URL = os.environ.get("LORELEY_IT_WEB_SITE_URL", "http://127.0.0.1:8002")

# `compose.test.yaml` の `web-site` サービスの名前と別名。どれも同じサーバ。
SITE_HOST = "web-site"
OTHER_HOST = "other-site"
ROBOTS_HOST = "robots-site"

# 設定できる下限。テストの所要時間を短くする。
REQUEST_INTERVAL_SECONDS = 0.5

LAST_MODIFIED = "Mon, 05 Jan 2026 03:04:05 GMT"
HTML_UTF8 = "text/html; charset=utf-8"

# サーバの応答 1 件の定義(項目は `web-site/server.py` の冒頭)。
Response = dict[str, Any]


def respond(
    status: int = 200,
    body: bytes = b"",
    *,
    content_type: str | None = None,
    last_modified: str | None = None,
    headers: dict[str, str] | None = None,
    **behaviour: Any,
) -> Response:
    """応答の定義を作る。`behaviour` は `delay_secs`・`truncate` など、サーバの振る舞い。"""
    all_headers = dict(headers or {})
    if content_type is not None:
        all_headers["Content-Type"] = content_type
    if last_modified is not None:
        all_headers["Last-Modified"] = last_modified
    return {
        "status": status,
        "headers": all_headers,
        "body_base64": base64.b64encode(body).decode(),
        **behaviour,
    }


def html_page(
    *links: str,
    text: str = "",
    title: str = "page",
    last_modified: str | None = LAST_MODIFIED,
    **behaviour: Any,
) -> Response:
    """`links` への `<a href>` と本文 `text` を持つ UTF-8 の HTML。"""
    anchors = "".join(f'<a href="{link}">link</a> ' for link in links)
    html = (
        f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{title}</title></head>'
        f"<body><p>{text}</p>{anchors}</body></html>"
    )
    return respond(
        body=html.encode(), content_type=HTML_UTF8, last_modified=last_modified, **behaviour
    )


def text_page(
    text: str, *, last_modified: str | None = LAST_MODIFIED, **behaviour: Any
) -> Response:
    return respond(
        body=text.encode(),
        content_type="text/plain; charset=utf-8",
        last_modified=last_modified,
        **behaviour,
    )


def redirect(location: str, status: int = 302) -> Response:
    return respond(status, headers={"Location": location})


class WebSite:
    """テスト 1 件分のサイト(`http://web-site/<source_id>/` の下)。

    ページの `name` は `<source_id>/` からの相対パス(サーバが受ける要求のパスと同じ形)。
    """

    def __init__(self, control: httpx.Client, source_id: str) -> None:
        self._control = control
        self.source_id = source_id

    def path(self, name: str) -> str:
        return f"/{self.source_id}/{name}"

    def url(self, name: str, *, host: str = SITE_HOST) -> str:
        return f"http://{host}{self.path(name)}"

    def define(self, name: str, *responses: Response) -> None:
        """要求のたびに `responses` を順に返し、最後の応答は繰り返す。定義し直すと先頭に戻る。"""
        self.define_key(self.path(name), *responses)

    def define_key(self, key: str, *responses: Response) -> None:
        """パスか「ホスト名 + パス」を指定して定義する(`<source_id>/` の外のページ用)。"""
        response = self._control.put("/_control/pages", json={key: list(responses)})
        expect_json(response, 200)

    def requests(self) -> list[dict[str, Any]]:
        """サーバが受けた要求のうち、パスかホストに `source_id` を含むもの(受けた順)。"""
        response = self._control.get("/_control/requests", params={"contains": self.source_id})
        return list(expect_json(response, 200))

    def requests_to(self, name: str) -> list[dict[str, Any]]:
        return [request for request in self.requests() if request["target"] == self.path(name)]


# --- データソースの登録とクロール ---


def _web_settings(start_urls: list[str], connector_config: dict[str, Any]) -> dict[str, Any]:
    return {
        "connector_config": {
            "start_urls": start_urls,
            "request_interval_seconds": REQUEST_INTERVAL_SECONDS,
            **connector_config,
        },
        "ttl": TTL_SECONDS,
        "ratio_threshold": RATIO_THRESHOLD,
        "min_delete_count": MIN_DELETE_COUNT,
    }


def register_web_source(
    api: CrawlerApi, source_id: str, start_urls: list[str], **connector_config: Any
) -> None:
    body = {
        "source_id": source_id,
        "connector_type": "web",
        **_web_settings(start_urls, connector_config),
    }
    expect_json(api.register_source(body), 201)


def update_web_source(
    api: CrawlerApi, source_id: str, start_urls: list[str], **connector_config: Any
) -> None:
    body = _web_settings(start_urls, connector_config)
    expect_json(api.update_source(source_id, body), 200)


def start_crawl(api: CrawlerApi, source_id: str) -> str:
    return start_job_ok(api.start_crawl(source_id), job_type="crawl", source_id=source_id)


def run_crawl_that_fails(
    api: CrawlerApi, opensearch: OpenSearchProbe, source_id: str, *detail_phrases: str
) -> dict[str, Any]:
    """クロールが列挙の失敗で `failed` になり、説明文に `detail_phrases` を含むことを確かめる。"""
    job = wait_for_job(opensearch, start_crawl(api, source_id))
    assert job["status"] == "failed", f"the crawl must fail: {job}"
    assert job["failure_reason"] == "enumeration_failed", f"the enumeration must fail: {job}"
    for phrase in detail_phrases:
        assert phrase in job["failure_detail"], (
            f"failure_detail must contain {phrase!r}: {job['failure_detail']}"
        )
    # ロックの解放はジョブの終了より後なので、次のクロールの起動が 409 にならないように待つ。
    wait_for_lock_released(opensearch, source_id)
    return job


def expire_documents(opensearch: OpenSearchProbe, source_id: str) -> int:
    """全文書を期限切れにする(次のクロールが正常に終われば、見つからない文書は削除される)。"""
    return opensearch.force_last_seen_at(source_id, utc_now() - EXPIRED_AGE)


def assert_nothing_was_deleted(
    opensearch: OpenSearchProbe, job: dict[str, Any], document_ids: set[str]
) -> None:
    """失敗したクロール `job` が、期限切れの文書 `document_ids` を削除していないこと。"""
    assert opensearch.source_document_ids(job["source_id"]) == document_ids, (
        "a failed enumeration must not delete the existing documents"
    )
    result = opensearch.fetch_deletion_result(job["job_id"])
    assert result is None or result["status"] != "deleted", (
        f"the Indexer must not have run the deletion for a failed crawl: {result}"
    )


def indexed_documents(opensearch: OpenSearchProbe, source_id: str) -> dict[str, dict[str, Any]]:
    """索引済みの文書を、`external_id`(Web では正規化した URL)をキーにして返す。"""
    return {
        hit["_source"]["external_id"]: hit["_source"]
        for hit in opensearch.source_documents(source_id)
    }


def search_phrase(opensearch: OpenSearchProbe, source_id: str, phrase: str) -> list[str]:
    """本文に語順どおり `phrase` を含む文書の `external_id`(日本語の確認用)。

    語順どおりの部分文字列は、2-gram のサブフィールド(`content.bi`)のフレーズで探す。
    """
    query = {
        "bool": {
            "filter": [{"term": {"source_id": source_id}}],
            "must": [{"match_phrase": {"content.bi": phrase}}],
        }
    }
    return sorted(hit["_source"]["external_id"] for hit in opensearch.search(SEARCH_INDEX, query))


def fetch_crawler_logs() -> str:
    """起動中の Crawler のコンテナのログ(標準出力と標準エラー出力)。"""
    container_id = _run_docker(
        "ps",
        "-q",
        "--filter",
        "label=com.docker.compose.project=loreley-it",
        "--filter",
        "label=com.docker.compose.service=crawler",
    ).strip()
    assert container_id, "the crawler container of loreley-it must be running"
    return _run_docker("logs", container_id)


def _run_docker(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", *arguments], capture_output=True, text=True, timeout=60, check=True
    )
    return result.stdout + result.stderr
