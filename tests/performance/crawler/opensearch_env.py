"""計測用の OpenSearch(compose の専用プロジェクト)の起動と、統計・検索応答時間の採取。"""

import json
import random
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = "loreley-perf"
# 開発用・結合テストのスタックと重ならないサブネット。
BACKEND_SUBNET = "10.231.61.0/24"
FRONTEND_SUBNET = "10.231.63.0/24"
SEARCH_ALIAS = "loreley-documents"
CRAWL_STATE_INDEX = "loreley-crawl-state"
NUM_SEARCH_DOCUMENTS = 5_000
STARTUP_TIMEOUT_SECS = 180
STATS_INTERVAL_SECS = 1.0
SEARCH_INTERVAL_SECS = 0.5
_VOCABULARY = (  # noqa: SIM905
    "経費 精算 申請 手順 休暇 勤怠 規程 開発 環境 構築 障害 対応 会議 議事録 設計 仕様 レビュー "
    "リリース 運用 監視 セキュリティ 研修 出張 備品 購入 契約 稟議 人事 評価 オンボーディング"
).split()

# 環境のプロキシ設定に影響されず、ループバックに直接つなぐ。
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_json(method: str, url: str, body: object = None, *, timeout_secs: float = 60) -> dict:
    """`body` が `str` なら NDJSON(`_bulk`)としてそのまま送る。"""
    data = None
    if body is not None:
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
    content_type = "application/x-ndjson" if isinstance(body, str) else "application/json"
    request = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": content_type}
    )
    with _OPENER.open(request, timeout=timeout_secs) as response:
        return json.loads(response.read())


class OpenSearchStack:
    def __init__(self, repo_root: Path, *, port: int) -> None:
        self.url = f"http://127.0.0.1:{port}"
        self._port = port
        self._repo_root = repo_root

    def __enter__(self) -> "OpenSearchStack":
        # 終了時の `down -v` が、このハーネスが作っていないものを消さないようにする。
        if self._resources("container") or self._resources("volume"):
            raise RuntimeError(f"compose project {PROJECT} already exists; remove it first")
        try:
            self._compose("up", "-d", "opensearch", "opensearch-init")
            self._wait_until_initialized()
        except BaseException:
            self._compose("down", "-v")
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self._compose("down", "-v")

    def _compose(self, *arguments: str) -> None:
        environment = {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": str(Path.home()),
            "PERF_OPENSEARCH_PORT": str(self._port),
            "OPENSEARCH_HEAP_SIZE": "512m",
            "LORELEY_COMPOSE_SUBNET": BACKEND_SUBNET,
            "LORELEY_COMPOSE_FRONTEND_SUBNET": FRONTEND_SUBNET,
        }
        command = [
            "docker",
            "compose",
            # 開発者の `deploy/compose/.env` の値(ヒープ・索引名など)を計測に持ち込まない。
            "--env-file",
            "/dev/null",
            "-p",
            PROJECT,
            "-f",
            str(self._repo_root / "deploy/compose/compose.yaml"),
            "-f",
            str(self._repo_root / "tests/performance/crawler/compose.perf.yaml"),
            *arguments,
        ]
        subprocess.run(command, env=environment, check=True, capture_output=True)

    def _resources(self, kind: str, *filters: str) -> list[str]:
        command = [
            "docker",
            kind,
            "ls",
            "-q",
            "--filter",
            f"label=com.docker.compose.project={PROJECT}",
        ]
        if kind == "container":
            command.append("-a")
        for item in filters:
            command += ["--filter", item]
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.split()

    def _wait_until_initialized(self) -> None:
        deadline = time.monotonic() + STARTUP_TIMEOUT_SECS
        while time.monotonic() < deadline:
            containers = self._resources(
                "container", "label=com.docker.compose.service=opensearch-init"
            )
            if containers:
                state = subprocess.run(
                    [
                        "docker",
                        "inspect",
                        "-f",
                        "{{.State.Status}} {{.State.ExitCode}}",
                        *containers,
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.split()
                if state[0] == "exited":
                    if state[1] != "0":
                        raise RuntimeError("opensearch-init failed")
                    return
            time.sleep(2)
        raise RuntimeError("OpenSearch did not start in time")

    def request(self, method: str, path: str, body: object = None) -> dict:
        return http_json(method, f"{self.url}{path}", body)

    def get_document(self, index: str, document_id: str) -> dict | None:
        try:
            return self.request("GET", f"/{index}/_doc/{document_id}")["_source"]
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise

    def count(self, index: str) -> int | None:
        """索引がなければ None。"""
        try:
            self.request("POST", f"/{index}/_refresh")
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            raise
        return self.request("GET", f"/{index}/_count")["count"]

    def seed_search_documents(self) -> None:
        """検索の応答時間を測る対象を入れる(Indexer が偽物なので、検索索引は空のままになる)。"""
        randomizer = random.Random(1)
        for start in range(0, NUM_SEARCH_DOCUMENTS, 500):
            lines = []
            for number in range(start, start + 500):
                document = {
                    "document_id": f"perf-{number}",
                    "source_id": "perf-search",
                    "title": " ".join(randomizer.choices(_VOCABULARY, k=5)),
                    "content": "。".join(
                        "".join(randomizer.choices(_VOCABULARY, k=8)) for _ in range(20)
                    ),
                }
                lines.append(json.dumps({"index": {"_id": f"perf-{number}"}}))
                lines.append(json.dumps(document, ensure_ascii=False))
            reply = self.request("POST", f"/{SEARCH_ALIAS}/_bulk", "\n".join(lines) + "\n")
            if reply["errors"]:
                raise RuntimeError("could not seed the search index")
        self.request("POST", f"/{SEARCH_ALIAS}/_refresh")

    def search_once_ms(self, randomizer: random.Random) -> float:
        query = {
            "size": 10,
            "query": {
                "multi_match": {
                    "query": " ".join(randomizer.choices(_VOCABULARY, k=2)),
                    "fields": ["title.kuromoji", "content.kuromoji", "title.bi", "content.bi"],
                }
            },
            "highlight": {"fields": {"content.kuromoji": {}}},
        }
        started = time.perf_counter()
        self.request("POST", f"/{SEARCH_ALIAS}/_search?request_cache=false", query)
        return (time.perf_counter() - started) * 1000

    def node_stats(self) -> dict:
        nodes = self.request("GET", "/_nodes/stats/jvm,process")["nodes"]
        node = next(iter(nodes.values()))
        collectors = node["jvm"]["gc"]["collectors"].values()
        return {
            "heap_used_bytes": node["jvm"]["mem"]["heap_used_in_bytes"],
            "gc_millis": sum(c["collection_time_in_millis"] for c in collectors),
            "cpu_millis": node["process"]["cpu"]["total_in_millis"],
            "cpu_percent": node["process"]["cpu"]["percent"],
        }

    def store_index_stats(self) -> dict[str, dict]:
        """検索の索引を除く `loreley-*` の索引ごとの、書き込み件数(累計)とサイズ。"""
        indices = self.request("GET", "/loreley-*/_stats/docs,store,indexing")["indices"]
        stats = {}
        for name, index in indices.items():
            if name.startswith(SEARCH_ALIAS):
                continue
            primaries = index["primaries"]
            stats[name] = {
                "index_total": primaries["indexing"]["index_total"],
                "delete_total": primaries["indexing"]["delete_total"],
                "docs": primaries["docs"]["count"],
                "store_bytes": primaries["store"]["size_in_bytes"],
            }
        return stats


class Sampler:
    """クロールの間、OpenSearch の統計と検索の応答時間を、別のスレッドで採り続ける。"""

    def __init__(self, stack: OpenSearchStack) -> None:
        self._stack = stack
        self._stopped = threading.Event()
        self.node_samples: list[dict] = []
        self.index_samples: list[dict[str, dict]] = []
        self.search_ms: list[float] = []
        self.num_errors = 0
        self._threads = [
            threading.Thread(target=self._repeat, args=(self._sample_stats, STATS_INTERVAL_SECS)),
            threading.Thread(target=self._repeat, args=(self._sample_search, SEARCH_INTERVAL_SECS)),
        ]
        self._randomizer = random.Random(2)

    def __enter__(self) -> "Sampler":
        for thread in self._threads:
            thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self._stopped.set()
        for thread in self._threads:
            thread.join()

    def _repeat(self, sample, interval_secs: float) -> None:
        while not self._stopped.is_set():
            try:
                sample()
            except OSError:
                # 負荷で応答できなかった回も結果に残し、採取は続ける。
                self.num_errors += 1
            self._stopped.wait(interval_secs)

    def _sample_stats(self) -> None:
        self.node_samples.append(self._stack.node_stats())
        self.index_samples.append(self._stack.store_index_stats())

    def _sample_search(self) -> None:
        self.search_ms.append(self._stack.search_once_ms(self._randomizer))
