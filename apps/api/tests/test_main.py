import json
import logging
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import certifi
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from loreley_api import main as main_module
from loreley_api.admin import build_admin_dependencies
from loreley_api.common.concurrency import BlockingRunner
from loreley_api.infrastructure.auth_store import AuthStoreConfig
from loreley_api.infrastructure.crawler_client import CrawlerClientConfig, HttpCrawlerClient
from loreley_api.infrastructure.opensearch import (
    IndexNames,
    OpenSearchConnectionConfig,
    OpenSearchRequestRelay,
    ReadOnlyConnection,
    ReadOnlyOpenSearch,
    resolve_ca_certs,
)
from loreley_api.infrastructure.probes import HttpHealthProbe
from loreley_api.main import (
    ADMIN_API_PREFIX,
    AUTH_API_PREFIX,
    SEARCH_API_PREFIX,
    build_app,
    build_lifespan,
    close_all,
    main,
)
from loreley_api.search import build_search_dependencies
from tests.api_config import SENTINEL_PASSWORD, make_admin_settings, make_api_config
from tests.fakes.fake_opensearch_client import FakeOpenSearchClient
from tests.fakes.in_memory_auth_store import InMemoryAuthStore
from tests.fakes.local_http_server import StubReply, local_http_server
from tests.fakes.self_signed_certificate import make_self_signed_certificate
from tests.infrastructure.opensearch.sample_responses import (
    hit,
    mget_doc,
    mget_response,
    msearch_response,
    scored_hit,
    search_response,
)
from tests.log_records import server_side_text
from tests.secret_assertions import assert_secret_absent
from tests.signed_in_app import LOCAL_ORIGIN, SignedInApp

SOURCE_DIRECTORY = Path(__file__).resolve().parents[1] / "src"
SENTINEL_PORT = "SENTINEL-PORT"
REQUIRED_ENVIRONMENT = {
    "opensearch_url": "http://opensearch.invalid:9200",
    "crawler_url": "http://crawler.invalid:8001",
    "indexer_url": "http://indexer.invalid:8000",
    "web_url": "http://web.invalid:80",
}


# 既定の索引名(`loreley-*`)とは別の名前。配線が既定値の埋め込みでなく、設定を使うことの確認用。
CONFIGURED_INDEX_NAMES = IndexNames(
    sources="configured-sources",
    jobs="configured-jobs",
    deletions="configured-deletions",
    search="configured-documents",
)


def test_the_built_app_serves_the_health_check() -> None:
    response = TestClient(build_app(make_api_config())).get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_the_built_app_answers_an_unknown_path_with_a_json_404() -> None:
    response = TestClient(build_app(make_api_config())).get("/nope")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.json()["error"]["code"] == "not_found"


def test_the_admin_api_is_mounted_and_answers_an_unknown_path_with_a_json_404(
    signed_in_app: SignedInApp,
) -> None:
    response = signed_in_app.client(build_app(make_api_config())).get(
        f"{ADMIN_API_PREFIX}/NO-SUCH-PATH"
    )

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "error": {"code": "not_found", "message": "the path is not defined", "retryable": False}
    }


def test_the_admin_api_has_no_documentation_or_openapi_by_default(
    signed_in_app: SignedInApp,
) -> None:
    client = signed_in_app.client(build_app(make_api_config()))

    for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        for prefix in ("", ADMIN_API_PREFIX):
            response = client.get(prefix + path)
            assert response.status_code == 404
            assert response.json()["error"]["code"] == "not_found"


def test_the_openapi_setting_publishes_the_admin_openapi_only_under_the_admin_prefix(
    signed_in_app: SignedInApp,
) -> None:
    """`LORELEY_API_OPENAPI_ENABLED=true` の設定が、サブアプリ側の公開に届く(外側は出さない)。"""
    config = make_api_config(admin=make_admin_settings(openapi_enabled=True))
    client = signed_in_app.client(build_app(config))

    published = client.get(f"{ADMIN_API_PREFIX}/openapi.json")

    assert published.status_code == 200
    assert published.json()["openapi"].startswith("3.")
    for path in ("/openapi.json", "/docs", "/redoc", f"{ADMIN_API_PREFIX}/docs"):
        assert client.get(path).status_code == 404


def test_the_access_log_of_the_admin_api_uses_the_dash_for_an_unknown_path(
    signed_in_app: SignedInApp,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)

    signed_in_app.client(build_app(make_api_config())).get(f"{ADMIN_API_PREFIX}/SENTINEL-ID")

    lines = [r.getMessage() for r in caplog.records if r.name == "loreley_api.access"]
    assert len(lines) == 1
    assert lines[0].startswith("GET - 404 ")
    assert "SENTINEL" not in lines[0]


def test_building_and_running_the_app_makes_no_network_access(
    signed_in_app: SignedInApp,
    forbid_network_connections: None,
) -> None:
    """組み立てと、lifespan(開始・終了)の実行まで、外部に接続しない。"""
    with signed_in_app.client(build_app(make_api_config())) as client:
        assert client.get("/healthz").status_code == 200


def test_the_secret_password_is_in_neither_the_responses_nor_the_logs(
    signed_in_app: SignedInApp,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """lifespan の開始・終了と、未知のパス(外側・Admin のマウント内)の 404 を通して確かめる。"""
    caplog.set_level(logging.DEBUG)
    response_texts: list[str] = []

    with signed_in_app.client(build_app(make_api_config())) as client:
        for path in ("/healthz", "/nope", f"{ADMIN_API_PREFIX}/NO-SUCH-PATH"):
            response_texts.append(client.get(path).text)

    assert any("not_found" in text for text in response_texts)  # 404 の本文も対象に入っている
    assert_secret_absent(
        SENTINEL_PASSWORD, response_text="".join(response_texts), records=caplog.records
    )


def test_the_health_check_is_logged_at_debug_and_other_paths_at_info(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """`debug_access_log_paths` の配線(`/healthz` は数秒おきに呼ばれるので DEBUG)。"""
    caplog.set_level(logging.DEBUG)
    client = TestClient(build_app(make_api_config()))

    client.get("/healthz")
    client.get("/nope")

    levels = [
        (record.getMessage().split(" ")[1], record.levelno)
        for record in caplog.records
        if record.name == "loreley_api.access"
    ]
    assert levels == [("/healthz", logging.DEBUG), ("-", logging.INFO)]


# --- Admin API の配線(Reader・索引名・クライアントの停止) ---


@pytest.fixture
def fake_opensearch(monkeypatch: pytest.MonkeyPatch) -> FakeOpenSearchClient:
    """OpenSearch の読み取り用クライアントを偽物に差し替える(組み立ては本物の Reader)。"""
    fake = FakeOpenSearchClient()
    connection = ReadOnlyConnection(client=ReadOnlyOpenSearch(fake), close=fake.close)
    monkeypatch.setattr("loreley_api.main.create_read_connection", lambda config: connection)
    return fake


def test_the_admin_api_reads_the_job_through_the_configured_indices(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    job = {"record_type": "job", "source_id": "docs", "job_type": "crawl", "status": "succeeded"}
    fake_opensearch.script("mget", mget_response(mget_doc("job-1", job)))
    fake_opensearch.script("search", search_response([hit("job-1")]))
    fake_opensearch.script("mget", mget_response(mget_doc("deletion_result-job-1", found=False)))

    response = signed_in_app.client(
        build_app(make_api_config(index_names=CONFIGURED_INDEX_NAMES))
    ).get(f"{ADMIN_API_PREFIX}/jobs/job-1")

    assert response.status_code == 200
    assert response.json()["status"] == "succeeded"
    assert [request.index for request in fake_opensearch.requests] == [
        "configured-jobs",
        "configured-jobs",
        "configured-deletions",
    ]


def test_the_admin_api_lists_the_sources_through_the_configured_indices(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    fake_opensearch.script(
        "search",
        search_response(
            [hit("docs", {"connector_type": "file_system", "status": "active"})], total=1
        ),
    )
    fake_opensearch.script("search", search_response(aggregations={"by_source": {"buckets": []}}))
    fake_opensearch.script(
        "search",
        search_response(
            total=2, aggregations={"by_source": {"buckets": [{"key": "docs", "doc_count": 2}]}}
        ),
    )

    response = signed_in_app.client(
        build_app(make_api_config(index_names=CONFIGURED_INDEX_NAMES))
    ).get(f"{ADMIN_API_PREFIX}/sources")

    assert response.status_code == 200
    [item] = response.json()["items"]
    assert (item["source_id"], item["document_count"], item["last_crawl"]) == ("docs", 2, None)
    # 設定・ジョブはそれぞれの索引、登録文書数は検索インデックスのエイリアスを読む。
    assert [request.index for request in fake_opensearch.requests] == [
        "configured-sources",
        "configured-jobs",
        "configured-documents",
    ]


def test_the_admin_api_reads_the_documents_of_a_source_through_the_configured_indices(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    fake_opensearch.script("mget", mget_response(mget_doc("docs", {})))
    fake_opensearch.script(
        "search",
        search_response(
            [hit("skip-docs-doc-1", {"document_id": "doc-1", "stage": "fetch"})], total=1
        ),
    )
    # 件数の対象の順: `document_count`、`extract_failed`、`oversize`、`summary_pending`。
    fake_opensearch.script(
        "msearch",
        msearch_response(
            search_response(total=5),
            search_response(total=2),
            search_response(total=1),
            search_response(total=0),
        ),
    )
    fake_opensearch.script("search", search_response([hit("doc-1")]))

    response = signed_in_app.client(
        build_app(make_api_config(index_names=CONFIGURED_INDEX_NAMES))
    ).get(f"{ADMIN_API_PREFIX}/sources/docs/documents", params={"tab": "skipped"})

    assert response.status_code == 200
    body = response.json()
    assert [(row["document_id"], row["existence"]) for row in body["items"]] == [
        ("doc-1", "existing")
    ]
    assert body["tab_counts"] == {
        "skipped": 1,
        "extract_failed": 2,
        "oversize": 1,
        "summary_pending": 0,
    }
    assert body["document_count"] == 5
    assert [request.index for request in fake_opensearch.requests] == [
        "configured-sources",
        "configured-jobs",
        None,  # msearch は、サブ要求ごとに索引を指定する
        "configured-documents",
    ]
    [msearch] = fake_opensearch.requests_of("msearch")
    assert [header["index"] for header in msearch.body[::2]] == [  # type: ignore[index]
        "configured-documents",
        "configured-documents",
        "configured-jobs",
        "configured-documents",
    ]


def test_the_admin_api_reads_the_cluster_and_serves_the_meta_from_the_settings(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    fake_opensearch.script(
        "cluster.health",
        {
            "cluster_name": "loreley",
            "status": "green",
            "number_of_nodes": 1,
            "active_shards": 1,
            "relocating_shards": 0,
            "initializing_shards": 0,
            "unassigned_shards": 0,
        },
    )
    fake_opensearch.script("cat.indices", [{"index": "a", "health": "green", "docs.count": "3"}])
    fake_opensearch.script("cat.shards", [])
    fake_opensearch.script("cat.nodes", [{"name": "node-1"}])
    client = signed_in_app.client(build_app(make_api_config()))

    cluster = client.get(f"{ADMIN_API_PREFIX}/opensearch/cluster")
    meta = client.get(f"{ADMIN_API_PREFIX}/meta")

    assert cluster.status_code == 200
    assert cluster.json()["indices"] == [{"name": "a", "status": "green", "document_count": 3}]
    assert meta.json() == {"cron_timezone": "Asia/Tokyo", "dashboards_url": None}


def test_the_admin_api_relays_to_the_configured_crawler_url_and_closes_the_client_on_stop(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    close_count = 0
    original_close = HttpCrawlerClient.close

    def counting_close(self: HttpCrawlerClient) -> None:
        nonlocal close_count
        close_count += 1
        original_close(self)

    monkeypatch.setattr(HttpCrawlerClient, "close", counting_close)
    accepted = {
        "job_id": "job-1",
        "job_type": "crawl",
        "source_id": "docs",
        "status": "queued",
        "trigger": "manual",
        "force_delete": False,
        "rewrite_mode": True,
        "resume_if_available": False,
        "queued_at": "2026-11-24T00:00:00.000Z",
    }

    with local_http_server() as crawler:
        crawler.set_default_reply(StubReply(202, json.dumps(accepted).encode()))
        config = make_api_config(crawler_client=CrawlerClientConfig(crawler.url, 3.0, 5.0))
        with signed_in_app.client(build_app(config)) as client:
            response = client.post(
                f"{ADMIN_API_PREFIX}/sources/docs/crawl-jobs", json={"rewrite_mode": True}
            )
            assert close_count == 0

        assert response.status_code == 202
        assert [request.request_line for request in crawler.requests] == [
            "POST /sources/docs/crawl-jobs HTTP/1.1"
        ]
    assert close_count == 1


def test_the_admin_api_relays_to_the_configured_opensearch_url_and_closes_the_relay_on_stop(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """EP-15 の配線: 設定の OpenSearch の URL・認証で中継し、停止で中継の層を閉じる。"""
    close_count = 0
    original_close = OpenSearchRequestRelay.close

    def counting_close(self: OpenSearchRequestRelay) -> None:
        nonlocal close_count
        close_count += 1
        original_close(self)

    monkeypatch.setattr(OpenSearchRequestRelay, "close", counting_close)

    with local_http_server() as opensearch:
        opensearch.set_default_reply(
            StubReply(200, b'{"cluster_name": "c"}', headers={"Content-Type": "application/json"})
        )
        connection = OpenSearchConnectionConfig(
            url=opensearch.url,
            username="user",
            password=SENTINEL_PASSWORD,
            verify_certs=False,
            ca_certs_path=None,
            request_timeout_seconds=5.0,
            max_retries=2,
            probe_timeout_seconds=3.0,
        )
        with signed_in_app.client(build_app(make_api_config(opensearch=connection))) as client:
            response = client.post(
                f"{ADMIN_API_PREFIX}/opensearch/request", json={"method": "GET", "path": "/?pretty"}
            )
            assert close_count == 0

        assert response.status_code == 200
        assert response.json() == {
            "status": 200,
            "content_type": "application/json",
            "body": '{"cluster_name": "c"}',
            "truncated": False,
        }
        [request] = opensearch.requests
        assert request.request_line == "GET /?pretty HTTP/1.1"
        assert request.headers["authorization"].startswith("Basic ")
    assert close_count == 1
    assert_secret_absent(SENTINEL_PASSWORD, response_text=response.text)


@pytest.mark.parametrize("ca_source", ["explicit-path", "ssl-cert-file", "certifi"])
def test_the_admin_api_verifies_the_https_opensearch_with_the_same_ca_as_the_read_client(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    ca_source: str,
) -> None:
    """EP-15 の配線: CA は `ca_certs_path`、なければ `SSL_CERT_FILE` → `SSL_CERT_DIR` → certifi。

    読み取り用(opensearch-py)と同じ決め方でないと、EP-15 だけ検証に失敗して 503 になる。
    certifi の場合は、システムの CA ストアでは検証できないことが、配線の確認になる。
    """
    certificate = make_self_signed_certificate(tmp_path, "opensearch")
    ca_path = str(certificate.certificate_path)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.delenv("SSL_CERT_DIR", raising=False)
    if ca_source == "ssl-cert-file":
        monkeypatch.setenv("SSL_CERT_FILE", ca_path)
    if ca_source == "certifi":
        monkeypatch.setattr(certifi, "where", lambda: ca_path)

    with local_http_server(certificate.server_context()) as opensearch:
        opensearch.set_default_reply(StubReply(200, b"{}"))
        connection = OpenSearchConnectionConfig(
            url=opensearch.url,
            username=None,
            password=None,
            verify_certs=True,
            ca_certs_path=ca_path if ca_source == "explicit-path" else None,
            request_timeout_seconds=5.0,
            max_retries=2,
            probe_timeout_seconds=3.0,
        )
        with signed_in_app.client(build_app(make_api_config(opensearch=connection))) as client:
            response = client.post(
                f"{ADMIN_API_PREFIX}/opensearch/request", json={"method": "GET", "path": "/"}
            )

        assert response.status_code == 200
        assert len(opensearch.requests) == 1


def test_the_admin_api_serves_the_dashboard_with_the_configured_targets_and_closes_the_probes(
    signed_in_app: SignedInApp,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """EP-13 の配線: 設定の確認先(Crawler・Indexer・`WEB_URL`)と、プローブ用の接続。"""
    probe_opensearch = FakeOpenSearchClient()
    probe_opensearch.script("cluster.health", {"status": "green"})
    monkeypatch.setattr(
        "loreley_api.main.create_probe_connection",
        lambda config: ReadOnlyConnection(
            client=ReadOnlyOpenSearch(probe_opensearch), close=probe_opensearch.close
        ),
    )
    http_probe_close_count = 0
    original_close = HttpHealthProbe.close

    def counting_close(self: HttpHealthProbe) -> None:
        nonlocal http_probe_close_count
        http_probe_close_count += 1
        original_close(self)

    monkeypatch.setattr(HttpHealthProbe, "close", counting_close)

    with local_http_server() as crawler, local_http_server() as indexer, local_http_server() as web:
        indexer.set_default_reply(StubReply(503))
        config = make_api_config(
            admin=make_admin_settings(
                crawler_url=crawler.url, indexer_url=indexer.url, web_url=web.url
            )
        )
        with signed_in_app.client(build_app(config)) as client:
            response = client.get(f"{ADMIN_API_PREFIX}/dashboard")
            assert probe_opensearch.close_count == 0
            assert http_probe_close_count == 0

        assert [request.request_line for request in crawler.requests] == ["GET /healthz HTTP/1.1"]
        assert [request.request_line for request in indexer.requests] == ["GET /healthz HTTP/1.1"]
        assert [request.request_line for request in web.requests] == ["GET /healthz HTTP/1.1"]

    assert response.status_code == 200
    states = {c["id"]: (c["state"], c["reason"]) for c in response.json()["components"]}
    assert states == {
        "crawler": ("normal", None),
        "indexer": ("abnormal", "unexpected_status"),
        "opensearch": ("normal", None),
        "api": ("normal", None),
        "web": ("normal", None),
        "opensearch-dashboards": ("not_configured", None),
        "embedding": ("not_configured", None),
        "llm": ("not_configured", None),
    }
    assert probe_opensearch.close_count == 1
    assert http_probe_close_count == 1


def test_the_opensearch_client_is_closed_when_the_app_stops(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    with signed_in_app.client(build_app(make_api_config())):
        assert fake_opensearch.close_count == 0

    assert fake_opensearch.close_count == 1


# --- Search API の配線(Reader・索引名・共有するクライアント・OpenAPI の設定) ---

DOCUMENT_ID = "a" * 64


def test_the_search_api_is_mounted_and_answers_an_unknown_path_with_a_json_404(
    signed_in_app: SignedInApp,
) -> None:
    response = signed_in_app.client(build_app(make_api_config())).get(
        f"{SEARCH_API_PREFIX}/NO-SUCH-PATH"
    )

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/json"
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "error": {"code": "not_found", "message": "the path is not defined", "retryable": False}
    }


def test_the_search_api_searches_the_configured_search_index(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    source = {
        "source_id": "docs",
        "title": "経費精算",
        "index_status": "indexed",
        "source_updated_at": "2026-11-20T01:02:03.456Z",
    }
    fake_opensearch.script("search", search_response([scored_hit(DOCUMENT_ID, source)], total=1))

    response = signed_in_app.client(
        build_app(make_api_config(index_names=CONFIGURED_INDEX_NAMES))
    ).get(f"{SEARCH_API_PREFIX}/documents", params={"q": "経費"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [item["document_id"] for item in body["items"]] == [DOCUMENT_ID]
    assert [request.index for request in fake_opensearch.requests] == ["configured-documents"]


def test_the_search_api_fetches_a_document_from_the_configured_search_index(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    fake_opensearch.script("mget", mget_response(mget_doc(DOCUMENT_ID, found=False)))

    response = signed_in_app.client(
        build_app(make_api_config(index_names=CONFIGURED_INDEX_NAMES))
    ).get(f"{SEARCH_API_PREFIX}/documents/{DOCUMENT_ID}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "document_not_found"
    assert [request.index for request in fake_opensearch.requests] == ["configured-documents"]


def test_the_search_api_lists_the_sources_through_the_configured_indices(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    fake_opensearch.script(
        "search",
        search_response(
            [hit("docs", {"connector_type": "file_system", "status": "active"})], total=1
        ),
    )
    fake_opensearch.script("search", search_response(aggregations={"by_source": {"buckets": []}}))
    fake_opensearch.script(
        "search",
        search_response(
            total=2, aggregations={"by_source": {"buckets": [{"key": "docs", "doc_count": 2}]}}
        ),
    )

    response = signed_in_app.client(
        build_app(make_api_config(index_names=CONFIGURED_INDEX_NAMES))
    ).get(f"{SEARCH_API_PREFIX}/sources")

    assert response.status_code == 200
    [item] = response.json()["items"]
    assert (item["source_id"], item["document_count"]) == ("docs", 2)
    # 設定・ジョブはそれぞれの索引、登録文書数は検索インデックスのエイリアスを読む(Admin と同じ)。
    assert [request.index for request in fake_opensearch.requests] == [
        "configured-sources",
        "configured-jobs",
        "configured-documents",
    ]


def test_admin_and_search_share_one_blocking_runner(
    signed_in_app: SignedInApp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """区分ごとの上限は 1 つの `BlockingRunner` が持つ。2 つ作ると、上限が機能ごとに別々になる。"""
    runners: dict[str, BlockingRunner] = {}
    original_admin = build_admin_dependencies
    original_search = build_search_dependencies

    def spy_admin(**kwargs: Any) -> Any:
        runners["admin"] = kwargs["runner"]
        return original_admin(**kwargs)

    def spy_search(**kwargs: Any) -> Any:
        runners["search"] = kwargs["runner"]
        return original_search(**kwargs)

    monkeypatch.setattr("loreley_api.main.build_admin_dependencies", spy_admin)
    monkeypatch.setattr("loreley_api.main.build_search_dependencies", spy_search)

    build_app(make_api_config())

    assert set(runners) == {"admin", "search"}
    assert isinstance(runners["search"], BlockingRunner)
    assert runners["search"] is runners["admin"]


def test_the_search_api_shares_the_read_client_and_closes_it_only_once_on_stop(
    signed_in_app: SignedInApp,
    fake_opensearch: FakeOpenSearchClient,
) -> None:
    """読み取りクライアントは Admin と共有する(Search 用に足さない)。停止で 1 度だけ閉じる。"""
    fake_opensearch.script("search", search_response(total=0))
    fake_opensearch.script("search", search_response(total=0))

    with signed_in_app.client(build_app(make_api_config())) as client:
        assert client.get(f"{SEARCH_API_PREFIX}/documents", params={"q": "経費"}).status_code == 200
        assert client.get(f"{ADMIN_API_PREFIX}/jobs").status_code == 200
        assert fake_opensearch.close_count == 0

    assert fake_opensearch.close_count == 1


def test_building_and_running_the_app_with_the_search_api_makes_no_network_access(
    signed_in_app: SignedInApp,
    forbid_network_connections: None,
) -> None:
    with signed_in_app.client(build_app(make_api_config())) as client:
        assert client.get(f"{SEARCH_API_PREFIX}/NO-SUCH-PATH").status_code == 404


def test_the_search_api_has_no_documentation_or_openapi_by_default(
    signed_in_app: SignedInApp,
) -> None:
    client = signed_in_app.client(build_app(make_api_config()))

    for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        response = client.get(f"{SEARCH_API_PREFIX}{path}")
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


def test_the_openapi_setting_publishes_the_search_openapi_only_under_the_search_prefix(
    signed_in_app: SignedInApp,
) -> None:
    """`config.openapi_enabled` が Search に届く。Admin は `config.admin` の設定のまま。"""
    client = signed_in_app.client(build_app(make_api_config(openapi_enabled=True)))

    published = client.get(f"{SEARCH_API_PREFIX}/openapi.json")

    assert published.status_code == 200
    assert published.json()["info"]["title"] == "Loreley Search API"
    assert client.get(f"{ADMIN_API_PREFIX}/openapi.json").status_code == 404
    for path in ("/openapi.json", "/docs", "/redoc", f"{SEARCH_API_PREFIX}/docs"):
        assert client.get(path).status_code == 404


# --- 認証・認可の配線(guard・Auth API・利用者の保存先・背景の処理) ---


@pytest.mark.parametrize(
    "path",
    [f"{ADMIN_API_PREFIX}/jobs", f"{SEARCH_API_PREFIX}/sources", f"{AUTH_API_PREFIX}/me"],
)
def test_the_built_app_refuses_a_request_without_credentials(
    signed_in_app: SignedInApp, path: str
) -> None:
    response = signed_in_app.anonymous_client(signed_in_app.build()).get(path)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthenticated"
    assert response.headers["cache-control"] == "no-store"


def test_the_auth_api_is_mounted_and_reads_the_same_store_as_the_guards(
    signed_in_app: SignedInApp,
) -> None:
    client = signed_in_app.client(signed_in_app.build())

    response = client.get(f"{AUTH_API_PREFIX}/me")

    assert response.json() == {
        "username": "admin",
        "role": "admin",
        "password_change_required": False,
        "is_guest": False,
    }
    assert client.get(f"{AUTH_API_PREFIX}/openapi.json").status_code == 404


def test_the_user_admin_api_uses_the_same_store_and_reads_the_principal_of_the_guard(
    signed_in_app: SignedInApp,
) -> None:
    client = signed_in_app.client(signed_in_app.build())

    listed = client.get(f"{ADMIN_API_PREFIX}/users")
    own_password = client.put(
        f"{ADMIN_API_PREFIX}/users/admin/password", json={"password": "another-passphrase"}
    )

    # `admin` がいる状態の初期セットアップは、guest を無効で作る。
    assert [(user["username"], user["enabled"]) for user in listed.json()["items"]] == [
        ("admin", True),
        ("guest", False),
    ]
    assert own_password.json()["error"]["code"] == "cannot_modify_self"


def test_the_public_origin_setting_reaches_the_guards_and_the_cookie(
    signed_in_app: SignedInApp,
) -> None:
    origin = "https://loreley.example.com"
    app = signed_in_app.build(make_api_config(public_origin=origin))
    client = TestClient(app, base_url=origin, headers={"Origin": origin})

    logged_in = client.post(
        f"{AUTH_API_PREFIX}/login",
        json={"username": "admin", "password": "correct-horse-battery"},
    )
    local = client.post(f"{AUTH_API_PREFIX}/logout", headers={"Origin": LOCAL_ORIGIN})

    assert logged_in.status_code == 200
    assert logged_in.headers["set-cookie"].startswith("__Host-loreley_session=")
    assert local.json()["error"]["code"] == "origin_not_allowed"


def test_the_auth_store_is_built_from_the_settings_and_closed_when_the_app_stops(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    store = InMemoryAuthStore()
    calls: list[tuple[AuthStoreConfig, str | None]] = []

    def create(config: AuthStoreConfig, *, ca_certs: str | None) -> InMemoryAuthStore:
        calls.append((config, ca_certs))
        return store

    monkeypatch.setattr(main_module, "create_auth_store", create)
    config = make_api_config()

    with TestClient(build_app(config)):
        assert store.close_count == 0

    assert calls == [(config.auth_store, resolve_ca_certs(config.opensearch))]
    assert store.close_count == 1


def test_starting_the_app_creates_the_initial_admin_and_opens_the_apis(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """起動前は 503 `setup_incomplete` で、背景の処理が初期管理者を作ると使える。"""
    store = InMemoryAuthStore()
    monkeypatch.setattr(main_module, "create_auth_store", lambda config, *, ca_certs: store)
    app = build_app(make_api_config())
    client = TestClient(app, base_url=LOCAL_ORIGIN, headers={"Origin": LOCAL_ORIGIN})
    credentials = {"username": "admin", "password": "admin"}

    before = client.post(f"{AUTH_API_PREFIX}/login", json=credentials)
    assert before.json()["error"]["code"] == "setup_incomplete"
    assert store.calls == []

    with client:
        deadline = time.monotonic() + 10
        while (
            login := client.post(f"{AUTH_API_PREFIX}/login", json=credentials)
        ).status_code != 200:
            assert login.status_code == 503 and time.monotonic() < deadline
            time.sleep(0.05)
        refused = client.get(f"{ADMIN_API_PREFIX}/jobs")

    assert login.json()["password_change_required"] is True
    assert refused.json()["error"]["code"] == "password_change_required"
    assert [thread.name for thread in threading.enumerate()].count("identity-maintenance") == 0


def test_building_the_app_with_the_real_auth_store_makes_no_network_access(
    forbid_network_connections: None,
) -> None:
    """背景の処理は lifespan で始めるので、組み立てだけなら接続しない。"""
    build_app(make_api_config())


# --- main()(uvicorn を差し替える。実際には起動しない) ---


def test_main_runs_uvicorn_once_with_the_settings_and_without_workers_or_reload(
    monkeypatch: pytest.MonkeyPatch, restore_logging: None
) -> None:
    for name, value in REQUIRED_ENVIRONMENT.items():
        monkeypatch.setenv(f"LORELEY_API_{name.upper()}", value)
    monkeypatch.setenv("LORELEY_API_HOST", "0.0.0.0")
    monkeypatch.setenv("LORELEY_API_PORT", "9090")
    monkeypatch.setenv("LORELEY_API_LOG_LEVEL", "DEBUG")
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: calls.append((args, kwargs)))

    main()

    [(args, kwargs)] = calls
    [app] = args
    assert isinstance(app, FastAPI)
    # `workers`・`reload` などがない = 単一プロセス(ワーカー数 1)。
    assert kwargs == {"host": "0.0.0.0", "port": 9090, "log_config": None, "access_log": False}
    assert logging.getLogger().level == logging.DEBUG  # `configure_logging` が呼ばれた


def test_main_does_not_set_a_graceful_shutdown_timeout(
    monkeypatch: pytest.MonkeyPatch, restore_logging: None
) -> None:
    """`timeout_graceful_shutdown` は指定しない(Indexer と同じ。AAM-P-28)。"""
    for name, value in REQUIRED_ENVIRONMENT.items():
        monkeypatch.setenv(f"LORELEY_API_{name.upper()}", value)
    calls: list[dict[str, object]] = []
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: calls.append(kwargs))

    main()

    assert "timeout_graceful_shutdown" not in calls[0]
    assert "lifespan" not in calls[0]  # uvicorn の既定(auto)で、外側の lifespan が実行される


# --- 停止時にクライアントを閉じる(外側の lifespan) ---


def test_the_clients_are_closed_when_the_app_stops() -> None:
    closed: list[str] = []
    app = FastAPI(lifespan=build_lifespan([lambda: closed.append("a"), lambda: closed.append("b")]))

    with TestClient(app):
        assert closed == []

    assert closed == ["a", "b"]


def test_a_failing_close_does_not_stop_the_others_and_logs_only_the_class_name(
    caplog: pytest.LogCaptureFixture,
) -> None:
    closed: list[str] = []

    def fail() -> None:
        raise OSError("SENTINEL-CLOSE-MESSAGE")

    close_all([lambda: closed.append("first"), fail, lambda: closed.append("last")])

    assert closed == ["first", "last"]
    [record] = caplog.records
    assert record.levelno == logging.ERROR
    assert "OSError" in record.getMessage()
    assert "SENTINEL" not in server_side_text(caplog.records)


def test_the_clients_are_closed_even_when_the_app_stops_after_a_failure() -> None:
    closed: list[str] = []
    app = FastAPI(lifespan=build_lifespan([lambda: closed.append("a")]))

    with pytest.raises(RuntimeError), TestClient(app):
        raise RuntimeError("stop")

    assert closed == ["a"]


# --- 実際のプロセス ---


def run_api(**values: str) -> subprocess.CompletedProcess[str]:
    all_values = {**REQUIRED_ENVIRONMENT, **values}
    environment = {f"LORELEY_API_{name.upper()}": value for name, value in all_values.items()}
    environment["PYTHONPATH"] = str(SOURCE_DIRECTORY)  # インストールされていなくても import できる
    # `PATH` などは渡さない(実行環境の `LORELEY_API_*` が混ざらないようにするため)。
    # `timeout` を超えると `run` が子プロセスを kill する(ハングしても、テストは止まる)。
    return subprocess.run(
        [sys.executable, "-m", "loreley_api.main"],
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def test_the_process_with_an_invalid_port_fails_without_showing_the_value() -> None:
    result = run_api(port=SENTINEL_PORT)

    assert result.returncode != 0
    assert "invalid settings: port: int_parsing" in result.stderr
    assert SENTINEL_PORT not in result.stdout + result.stderr
    assert result.stderr.strip().splitlines()[-1].startswith("loreley_api.config.ConfigError")


def test_the_process_without_the_required_settings_fails_without_showing_values() -> None:
    environment = {"PYTHONPATH": str(SOURCE_DIRECTORY), "LORELEY_API_CRAWLER_URL": "ftp://SENTINEL"}
    result = subprocess.run(
        [sys.executable, "-m", "loreley_api.main"],
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert result.returncode != 0
    assert "opensearch_url: missing" in result.stderr
    assert "crawler_url: url_scheme" in result.stderr
    assert "SENTINEL" not in result.stdout + result.stderr
