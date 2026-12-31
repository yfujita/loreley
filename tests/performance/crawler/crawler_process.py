"""計測対象の Crawler のプロセス。`measure.py` が、対象のソースツリーの venv で起動する。

`main.main()` と同じ手順(`assemble` -> `start_components` -> uvicorn)を、次の 2 点だけ替えて動かす。
- Indexer は偽物: 呼び出しの内容を保持せず、件数と要約値だけを数える(偽物がメモリを使うと、
  Crawler のピーク RSS を正しく測れないため)
- Web Connector は、合成サイト(127.0.0.1)に接続でき、要求の間隔を待たない(間隔の待ちは処理の
  時間ではないので、所要時間から除く)

環境変数は `LORELEY_CRAWLER_*` に加えて、`PERF_RESULT_PATH`(終了時に書く JSON)、`PERF_SITE_HOST`。
"""

import hashlib
import json
import os
import resource
import signal
import socket
import sys
import time
from dataclasses import replace
from pathlib import Path

import uvicorn
from loreley_crawler.common.clock import SystemClock
from loreley_crawler.common.log_setup import configure_logging
from loreley_crawler.config import load_config
from loreley_crawler.connectors.filesystem import FileSystemConnectorType
from loreley_crawler.connectors.registry import ConnectorRegistry
from loreley_crawler.connectors.web import WebConnectorType, WebNet
from loreley_crawler.documents.document_id import compute_document_id
from loreley_crawler.infrastructure.indexer_client import (
    BatchResults,
    Change,
    CrawlStatus,
    DeletionRecordsDeleted,
    DiscardResult,
    DocumentRegistered,
    DocumentsDeleted,
    IndexerClient,
    LastSeenEntry,
    LastSeenResult,
    LastSeenResults,
    Succeeded,
)
from loreley_crawler.main import (
    assemble,
    create_backends,
    http_server_options,
    start_components,
    stop_components,
)

_DIGEST_MODULUS = 1 << 256


class CountingIndexerClient(IndexerClient):
    def __init__(self) -> None:
        self.stats = {
            "register_calls": 0,
            "registered_documents": 0,
            "last_seen_calls": 0,
            "last_seen_ids": 0,
            "finish_outcome": None,
            "finish_enumerated_count": None,
            "finish_received_epoch_secs": None,
        }
        self._source_ids: dict[str, str] = {}
        # 順序に依らない要約値。変更の前後で、同じ文書の集合を登録したかを比べる。
        self._registered_digest = 0

    def summary(self) -> dict:
        return {**self.stats, "registered_digest": f"{self._registered_digest:064x}"}

    def start_crawl(self, *, crawl_id, source_id, **_):
        self._source_ids[crawl_id] = source_id
        return Succeeded()

    def report_last_seen(self, source_id, *, document_ids, **_):
        self.stats["last_seen_calls"] += 1
        self.stats["last_seen_ids"] += len(document_ids)
        # 索引が空の初回クロールと同じ応答。
        return LastSeenResults(
            entries=tuple(LastSeenEntry(i, LastSeenResult.NOT_FOUND) for i in document_ids)
        )

    def register_documents(self, source_id, *, documents, **_):
        self.stats["register_calls"] += 1
        self.stats["registered_documents"] += len(documents)
        results = []
        for document in documents:
            digest = hashlib.sha256(document.external_id.encode()).digest()
            self._registered_digest = (
                self._registered_digest + int.from_bytes(digest, "big")
            ) % _DIGEST_MODULUS
            document_id = compute_document_id(source_id, document.external_id)
            results.append(
                DocumentRegistered(
                    document.external_id, document_id, Change.CREATED, extract_failed=False
                )
            )
        return BatchResults(documents=tuple(results))

    def finish_crawl(self, crawl_id, *, outcome, enumerated_count=None, **_):
        self.stats["finish_outcome"] = outcome.value
        self.stats["finish_enumerated_count"] = enumerated_count
        self.stats["finish_received_epoch_secs"] = time.time()
        return Succeeded()

    def get_crawl_status(self, crawl_id):
        return CrawlStatus(
            crawl_id,
            self._source_ids[crawl_id],
            "deleted",
            finish_received_at="2026-01-01T00:00:00.000Z",
        )

    def discard_deletions(self, source_id, **_):
        return DiscardResult(discarded_crawl_ids=())

    def delete_documents(self, source_id, **_):
        return DocumentsDeleted(deleted_count=0)

    def delete_deletion_records(self, source_id, **_):
        return DeletionRecordsDeleted(deleted=True)


def resolve_perf_site(host: str, port: int) -> list:
    if host != os.environ["PERF_SITE_HOST"]:
        raise socket.gaierror(socket.EAI_NONAME, "unknown host")
    return [(socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", ("127.0.0.1", port))]


def max_rss_bytes() -> int:
    max_rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return max_rss if sys.platform == "darwin" else max_rss * 1024


def main() -> None:
    config = load_config()
    configure_logging(level=config.log_level, secrets=config.log_secrets)
    indexer = CountingIndexerClient()
    registry = ConnectorRegistry(
        {
            "file_system": FileSystemConnectorType(None, config.file_system),
            "web": WebConnectorType(
                config.web,
                WebNet(resolve=resolve_perf_site, allow_loopback=True),
                sleep=lambda _secs: None,
            ),
        }
    )
    backends = replace(create_backends(config), indexer_client=indexer)
    components = assemble(config, backends, clock=SystemClock(), connector_registry=registry)
    app = start_components(components)
    # uvicorn は停止の後にシグナルを再送出するので、結果を書けるように受けるだけにする。
    signal.signal(signal.SIGTERM, lambda *_: None)
    try:
        uvicorn.run(app, **http_server_options(config))
    finally:
        stop_components(components)
        cpu = resource.getrusage(resource.RUSAGE_SELF)
        result = {
            "max_rss_bytes": max_rss_bytes(),
            "cpu_secs": cpu.ru_utime + cpu.ru_stime,
            "indexer": indexer.summary(),
        }
        Path(os.environ["PERF_RESULT_PATH"]).write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main()
