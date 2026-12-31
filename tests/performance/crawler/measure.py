"""Crawler の性能を、単独のプロセス・偽物の Indexer・実物の OpenSearch で測る(Issue #179)。

使い方(リポジトリのルートで。Docker と uv が要る):

    uv run --project apps/crawler python tests/performance/crawler/measure.py \
        --crawler-dir <測る側の apps/crawler> --label <結果の名前> --output-dir <結果の置き場> \
        --work-dir <合成ファイルとログの置き場> [--scenario web-small ...] [--env 名前=値 ...]

- 変更前と比べるときは、`git worktree add <dir> <commit>` の `<dir>/apps/crawler` を指定する。
- `--env` は Crawler の環境変数を足す(設定を替えた比較用)。
- シナリオごとに、compose のプロジェクト `loreley-perf` を作り直し、終了時に `down -v` する。
- 結果は `<output-dir>/<label>-<scenario>.json`。
- OpenSearch の CPU・GC の時間は、ジョブの終了までと、その後の状態の掃除の分(`cleanup_*`)を分ける。
  検索の応答時間も `during_crawl` と `during_cleanup` に分ける。ヒープ・索引の件数とサイズは、掃除の
  終わりまでを通して採る。

限界: 1 台での合成データの結果で、実サイト・実ファイルサーバー・実 Indexer の値ではない。
"""

import argparse
import json
import os
import platform
import signal
import socket
import statistics
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from opensearch_env import CRAWL_STATE_INDEX, OpenSearchStack, Sampler, http_json
from synthetic import SyntheticSite, ensure_file_tree

HARNESS_DIR = Path(__file__).resolve().parent
REPO_ROOT = HARNESS_DIR.parents[2]
SITE_HOST = "perf-site.test"
SOURCE_ID = "perf"
DEFAULT_OPENSEARCH_PORT = 9213
# URL(文書の ID の元)を測定の間で同じにするため、空いていれば固定のポートを使う。
DEFAULT_SITE_PORT = 18765
RSS_INTERVAL_SECS = 0.2
JOB_TIMEOUT_SECS = 3 * 60 * 60
CLEANUP_TIMEOUT_SECS = 10 * 60
IDLE_SEARCHES = 60
SUCCEEDED_STATUSES = {"succeeded", "partially_succeeded"}
TERMINAL_STATUSES = SUCCEEDED_STATUSES | {"failed", "cancelled"}
MIB = 1024 * 1024


@dataclass(frozen=True)
class Scenario:
    connector_type: str
    # Web: 発見する URL の数。File System: ファイルの数。
    size: int
    # Web: `max_pages`。File System: ディレクトリの数。
    secondary: int


SCENARIOS = {
    "web-small": Scenario("web", 10_000, 1_000),
    "web-large": Scenario("web", 100_000, 1_000),
    "web-xlarge": Scenario("web", 300_000, 3_000),
    "fs-small": Scenario("file_system", 10_000, 1_000),
    "fs-large": Scenario("file_system", 100_000, 10_000),
}


def free_port(preferred: int) -> int:
    for port in (preferred, 0):
        with socket.socket() as probe:
            # 直前の実行の TIME_WAIT で固定のポートを逃すと、Web の URL(文書の ID の元)が変わり、
            # 登録した文書の集合の要約値を実行の間で比べられなくなる。
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
            return probe.getsockname()[1]
    raise RuntimeError("no free port")


def rss_bytes(pid: int) -> int:
    output = subprocess.run(
        ["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True
    ).stdout.strip()
    return int(output) * 1024 if output else 0


class CrawlerProcess:
    def __init__(
        self,
        crawler_dir: Path,
        *,
        opensearch_url: str,
        work_dir: Path,
        name: str,
        extra_env: dict[str, str],
    ) -> None:
        self._crawler_dir = crawler_dir
        self.port = free_port(18001)
        self.url = f"http://127.0.0.1:{self.port}"
        self.log_path = work_dir / f"{name}.log"
        self._result_path = work_dir / f"{name}.process.json"
        self._environment = {
            "PATH": os.environ["PATH"],
            "HOME": os.environ["HOME"],
            "PERF_RESULT_PATH": str(self._result_path),
            "PERF_SITE_HOST": SITE_HOST,
            "LORELEY_CRAWLER_OWNER": "crawler-perf",
            "LORELEY_CRAWLER_HTTP_PORT": str(self.port),
            "LORELEY_CRAWLER_OPENSEARCH_URL": opensearch_url,
            "LORELEY_CRAWLER_INDEXER_URL": "http://indexer.invalid:8000",
            "LORELEY_CRAWLER_POLLING_INTERVAL_SECONDS": "0.2",
            **extra_env,
        }

    def __enter__(self) -> "CrawlerProcess":
        with self.log_path.open("w") as log:
            self._process = subprocess.Popen(
                [
                    str(self._crawler_dir / ".venv/bin/python"),
                    str(HARNESS_DIR / "crawler_process.py"),
                ],
                env=self._environment,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
        try:
            self._wait_until_listening()
        except BaseException:
            # `__enter__` が失敗すると `__exit__` は呼ばれないので、ここで止める。
            self.stop()
            raise
        return self

    def __exit__(self, *_: object) -> None:
        self.stop()

    @property
    def pid(self) -> int:
        return self._process.pid

    def check_alive(self) -> None:
        if self._process.poll() is not None:
            raise RuntimeError(f"the crawler process exited; see {self.log_path}")

    def stop(self) -> None:
        if self._process.poll() is not None:
            return
        self._process.send_signal(signal.SIGTERM)
        try:
            self._process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()

    def result(self) -> dict:
        return json.loads(self._result_path.read_text(encoding="utf-8"))

    def _wait_until_listening(self) -> None:
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            self.check_alive()
            try:
                http_json("GET", f"{self.url}/healthz", timeout_secs=2)
                return
            except OSError:
                time.sleep(0.2)
        raise RuntimeError(f"the crawler did not start; see {self.log_path}")


def percentiles(values: list[float]) -> dict:
    if not values:
        return {"count": 0}
    ordered = sorted(values)
    p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    return {
        "count": len(ordered),
        "p50_ms": round(statistics.median(ordered), 1),
        "p95_ms": round(p95, 1),
        "max_ms": round(ordered[-1], 1),
    }


def summarize_indices(before: dict, samples: list[dict], final: dict) -> dict:
    summary = {}
    for name in sorted(final):
        start = before.get(name, {"index_total": 0, "delete_total": 0})
        observed = [sample[name] for sample in [*samples, final] if name in sample]
        summary[name] = {
            "index_ops": final[name]["index_total"] - start["index_total"],
            "delete_ops": final[name]["delete_total"] - start["delete_total"],
            "peak_docs": max(item["docs"] for item in observed),
            "final_docs": final[name]["docs"],
            "peak_store_bytes": max(item["store_bytes"] for item in observed),
            "final_store_bytes": final[name]["store_bytes"],
        }
    return summary


def wait_for_job(stack: OpenSearchStack, crawler: CrawlerProcess, job_id: str) -> tuple[dict, int]:
    """ジョブが終端になりロックが解放されるまで、RSS を採りながら待つ。"""
    deadline = time.monotonic() + JOB_TIMEOUT_SECS
    peak_rss = 0
    next_job_check = 0.0
    while time.monotonic() < deadline:
        crawler.check_alive()
        peak_rss = max(peak_rss, rss_bytes(crawler.pid))
        if time.monotonic() >= next_job_check:
            next_job_check = time.monotonic() + 1
            try:
                job = stack.get_document("loreley-jobs", job_id)
                is_finished = job is not None and job["status"] in TERMINAL_STATUSES
                if is_finished and stack.get_document("loreley-jobs", f"lock-{SOURCE_ID}") is None:
                    return job, peak_rss
            except OSError:
                pass  # 負荷で応答できなければ、次の周期で読み直す
        time.sleep(RSS_INTERVAL_SECS)
    raise RuntimeError("the job did not finish in time")


def wait_for_state_cleanup(stack: OpenSearchStack, finish_epoch_secs: float) -> float | None:
    """終了通知から、状態の索引が空になるまでの秒数。索引がない(変更前)なら None。"""
    deadline = time.monotonic() + CLEANUP_TIMEOUT_SECS
    while time.monotonic() < deadline:
        num_documents = stack.count(CRAWL_STATE_INDEX)
        if num_documents is None:
            return None
        if num_documents == 0:
            return round(time.time() - finish_epoch_secs, 1)
        time.sleep(1)
    raise RuntimeError("the crawl state was not cleaned up in time")


def elapsed_secs(job: dict) -> float:
    started = datetime.fromisoformat(job["started_at"])
    finished = datetime.fromisoformat(job["finished_at"])
    return round((finished - started).total_seconds(), 1)


def run_crawl(
    args: argparse.Namespace, name: str, connector_type: str, connector_config: dict
) -> dict:
    with OpenSearchStack(REPO_ROOT, port=free_port(DEFAULT_OPENSEARCH_PORT)) as stack:
        stack.seed_search_documents()
        with CrawlerProcess(
            args.crawler_dir,
            opensearch_url=stack.url,
            work_dir=args.work_dir,
            name=name,
            extra_env=args.env,
        ) as crawler:
            http_json(
                "POST",
                f"{crawler.url}/sources",
                {
                    "source_id": SOURCE_ID,
                    "connector_type": connector_type,
                    "connector_config": connector_config,
                    "ttl": 2_592_000,
                    "ratio_threshold": 0.3,
                    "min_delete_count": 10,
                },
            )
            time.sleep(5)  # 投入直後のマージが落ち着くのを待つ
            with Sampler(stack) as idle:
                time.sleep(IDLE_SEARCHES * 0.5)
            idle_rss = rss_bytes(crawler.pid)
            indices_before = stack.store_index_stats()
            node_before = stack.node_stats()
            started = time.monotonic()
            with Sampler(stack) as sampler:
                accepted = http_json("POST", f"{crawler.url}/sources/{SOURCE_ID}/crawl-jobs")
                job, sampled_peak_rss = wait_for_job(stack, crawler, accepted["job_id"])
                wall_secs = time.monotonic() - started
                if job["status"] not in SUCCEEDED_STATUSES:
                    # 失敗したクロールは状態を残すので、掃除を待っても終わらない。
                    raise RuntimeError(
                        f"the crawl job ended as {job['status']}: "
                        f"failure_reason={job.get('failure_reason')}; see {crawler.log_path}"
                    )
                node_after = stack.node_stats()
                num_searches_during_job = len(sampler.search_ms)
                crawler.check_alive()
                finish_epoch = time.time()
                cleanup_secs = wait_for_state_cleanup(stack, finish_epoch)
                # 掃除を待つ間の 1 秒ごとの件数の確認(refresh を含む)の分も入る。
                node_after_cleanup = stack.node_stats()
            stack.request("POST", "/loreley-*/_flush")
            stack.request("POST", "/loreley-*/_refresh")
            indices_final = stack.store_index_stats()
            crawler.stop()
            process = crawler.result()

    finish_received = process["indexer"]["finish_received_epoch_secs"]
    if cleanup_secs is not None and finish_received is not None:
        # 待ち始めの時刻ではなく、終了通知の受信からの秒数にする。
        cleanup_secs = round(cleanup_secs + finish_epoch - finish_received, 1)
    heap = [sample["heap_used_bytes"] for sample in sampler.node_samples]
    return {
        "job": {
            "status": job["status"],
            "failure_reason": job.get("failure_reason"),
            "registration": job.get("registration"),
            "warnings": job.get("warnings"),
            "elapsed_secs": elapsed_secs(job),
            "wall_secs": round(wall_secs, 1),
        },
        "crawler": {
            "idle_rss_mib": round(idle_rss / MIB, 1),
            "peak_rss_mib": round(process["max_rss_bytes"] / MIB, 1),
            "sampled_peak_rss_mib": round(sampled_peak_rss / MIB, 1),
            "rss_increase_mib": round((process["max_rss_bytes"] - idle_rss) / MIB, 1),
            "cpu_secs": round(process["cpu_secs"], 1),
        },
        "indexer_fake": process["indexer"],
        "opensearch": {
            "heap_used_max_mib": round(max(heap) / MIB, 1),
            "heap_used_mean_mib": round(statistics.mean(heap) / MIB, 1),
            "gc_millis": node_after["gc_millis"] - node_before["gc_millis"],
            "cpu_secs": round((node_after["cpu_millis"] - node_before["cpu_millis"]) / 1000, 1),
            "cpu_average_cores": round(
                (node_after["cpu_millis"] - node_before["cpu_millis"]) / 1000 / wall_secs, 2
            ),
            "cpu_percent_max": max(sample["cpu_percent"] for sample in sampler.node_samples),
            "cleanup_gc_millis": node_after_cleanup["gc_millis"] - node_after["gc_millis"],
            "cleanup_cpu_secs": round(
                (node_after_cleanup["cpu_millis"] - node_after["cpu_millis"]) / 1000, 1
            ),
            "indices": summarize_indices(indices_before, sampler.index_samples, indices_final),
            "sampling_errors": idle.num_errors + sampler.num_errors,
        },
        "search": {
            "idle": percentiles(idle.search_ms),
            "during_crawl": percentiles(sampler.search_ms[:num_searches_during_job]),
            "during_cleanup": percentiles(sampler.search_ms[num_searches_during_job:]),
        },
        "state_cleanup_secs": cleanup_secs,
    }


def run_scenario(args: argparse.Namespace, scenario_name: str) -> dict:
    scenario = SCENARIOS[scenario_name]
    name = f"{args.label}-{scenario_name}"
    if scenario.connector_type == "file_system":
        root = ensure_file_tree(
            args.work_dir, num_files=scenario.size, num_directories=scenario.secondary
        )
        result = run_crawl(args, name, "file_system", {"root": str(root)})
        return {"conditions": {"files": scenario.size, "directories": scenario.secondary}, **result}

    max_pages = args.max_pages or scenario.secondary
    with SyntheticSite(num_urls=scenario.size, port=free_port(DEFAULT_SITE_PORT)) as site:
        config = {
            "start_urls": [f"http://{SITE_HOST}:{site.port}/"],
            "max_pages": max_pages,
            "request_interval_seconds": 0.5,
        }
        result = run_crawl(args, name, "web", config)
        conditions = {
            "discovered_urls": site.num_linked_urls,
            "max_pages": max_pages,
            "requests_served": site.num_requests,
        }
    return {"conditions": conditions, **result}


def git_commit(directory: Path) -> str:
    def git(*arguments: str) -> str:
        command = ["git", "-C", str(directory), *arguments]
        return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()

    is_modified = bool(git("status", "--porcelain", "--", "."))
    return git("rev-parse", "--short", "HEAD") + ("+uncommitted" if is_modified else "")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--crawler-dir", type=Path, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, required=True)
    parser.add_argument("--scenario", action="append", choices=sorted(SCENARIOS))
    parser.add_argument("--max-pages", type=int, help="Web の max_pages を替える")
    parser.add_argument("--env", action="append", default=[], metavar="NAME=VALUE")
    args = parser.parse_args()
    args.env = dict(item.split("=", 1) for item in args.env)
    args.scenario = args.scenario or list(SCENARIOS)
    args.crawler_dir = args.crawler_dir.resolve()
    args.work_dir = args.work_dir.resolve()
    return args


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    args.work_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["uv", "sync", "--project", str(args.crawler_dir), "--quiet"], check=True)
    commit = git_commit(args.crawler_dir)
    for scenario_name in args.scenario:
        result = {
            "label": args.label,
            "scenario": scenario_name,
            "commit": commit,
            "env": args.env,
            "host": {"platform": platform.platform(), "cpus": os.cpu_count()},
            **run_scenario(args, scenario_name),
        }
        output = args.output_dir / f"{args.label}-{scenario_name}.json"
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
