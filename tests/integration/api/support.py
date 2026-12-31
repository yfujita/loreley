"""結合テストの共通部品(テストから import して使う。pytest のフィクスチャは conftest.py)。

含むもの:
  - 接続先・索引名・待ちの上限などの定数
  - `document_id` の**独立実装**(api・Crawler・Indexer のコードは import しない。実装の誤りを
    テストが同じ誤りで見逃さないため)
  - Admin API の HTTP クライアント(`AdminApi`。15 エンドポイントと `/healthz`)
  - Search API の HTTP クライアント(`SearchApi`。SEP-01〜03。同じ `api` の `/api/search/v1`)
  - OpenSearch を直接読む検証ヘルパ(`OpenSearchProbe`。書き込みは前提作りの 2 つだけで、
    任意のリクエストを送る口は持たない)
  - 検索インデックスへ合成文書を直接書く `SyntheticDocumentWriter`(Search の結合テスト用。
    書き込み先を `loreley-it` の専用スタックに限り、自分が使った `source_id` の文書だけを消す。
    確認できなければ書かずに失敗する)
  - 検索対象のディレクトリを `source_id` ごとに作る `SourceDirectory`
  - 応答の検査(`expect_json`・`expect_error`)と、待ち(`poll_until` と各待ちヘルパ)
  - 障害系だけが使う `ComposeControl`(`docker compose stop/start`。許可リストとプロジェクトを固定)

設計上の位置づけ:
  Admin API は書き込みをすべて Crawler の HTTP 経由で行い、読み取りは OpenSearch を直接読む
  (admin-api 1.1)。そのため、判定は Admin API の応答を主とし、必要なものは OpenSearch の実データを
  テストが直接読んで独立に計算した期待値と照合する。Crawler の API は、テストから直接呼ばない。
"""

import hashlib
import itertools
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import threading
import time
import unicodedata
import uuid
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

# --- 接続先(compose が 127.0.0.1 だけに publish したポート。環境変数で上書きできる) ---
ADMIN_API_URL = os.environ.get("LORELEY_IT_API_URL", "http://127.0.0.1:8080")
CRAWLER_URL = os.environ.get("LORELEY_IT_CRAWLER_URL", "http://127.0.0.1:8001")
INDEXER_URL = os.environ.get("LORELEY_IT_INDEXER_URL", "http://127.0.0.1:8000")
OPENSEARCH_URL = os.environ.get("LORELEY_IT_OPENSEARCH_URL", "http://127.0.0.1:9203")

# Admin API のパスは、このプレフィックス配下(`/healthz` だけがルート直下)。
ADMIN_API_PREFIX = "/api/admin/v1"
# Search API は同じ `api`(同じ URL)の別のサブアプリ。
SEARCH_API_PREFIX = "/api/search/v1"

# --- 索引名(検索インデックスはエイリアス。infra/opensearch の init が作る) ---
# compose で変えられるが、一括スクリプトは既定値に固定する。手動で変えたときは、compose と同じ
# 環境変数を pytest にも渡す(未指定は compose の既定)。
SEARCH_INDEX = os.environ.get("LORELEY_SEARCH_INDEX_ALIAS", "loreley-documents")
DELETIONS_INDEX = os.environ.get("LORELEY_DELETIONS_INDEX_NAME", "loreley-deletions")
JOBS_INDEX = os.environ.get("LORELEY_JOBS_INDEX_NAME", "loreley-jobs")
SOURCES_INDEX = os.environ.get("LORELEY_SOURCES_INDEX_NAME", "loreley-sources")
MAINTENANCE_RECORD_ID = "maintenance"
# opensearch-init が作る 6 つの索引(検索インデックスは実体名。エイリアスは `SEARCH_INDEX`)。
EXPECTED_INDEX_NAMES = frozenset(
    {
        "loreley-documents-000001",
        "loreley-deletions",
        "loreley-jobs",
        "loreley-sources",
        "loreley-users",
        "loreley-sessions",
    }
)

# --- 検索対象のディレクトリ ---
# ホスト側は compose の `CRAWLER_DOCUMENTS_DIR`(スクリプトが export する)と同じ場所。
# Crawler はこれを `:ro` で `/data/documents` に mount している(api は mount しない)。
REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS_DIR = Path(os.environ.get("CRAWLER_DOCUMENTS_DIR") or Path(__file__).parent / "data")
CONTAINER_DOCUMENTS_ROOT = "/data/documents"
# テストが検索対象のディレクトリへコピーする固定のファイル(samples/README.md)。
SAMPLES_DIR = Path(__file__).parent / "samples"

# --- 待ち(間隔と上限を明示する。上限を超えたら、最後の状態つきで失敗させる) ---
# ジョブの完了。compose.test.yaml のポーリング上限(120 秒)より短くし、Crawler の失敗でジョブが
# 居座ったときは、Crawler 側の打ち切りより先にテストが原因つきで失敗する。
# クロール 1 回は約 10〜12 秒。
JOB_WAIT_TIMEOUT_SECONDS = 90.0
JOB_POLL_INTERVAL_SECONDS = 0.5
# `running` の観測(起動 202 から Job Runner が実行を始めるまで)。
RUNNING_WAIT_TIMEOUT_SECONDS = 30.0
RUNNING_POLL_INTERVAL_SECONDS = 0.2
# ロックの解放。ジョブ記録が終端になった後に Job Runner が解放する。
LOCK_WAIT_TIMEOUT_SECONDS = 30.0
LOCK_POLL_INTERVAL_SECONDS = 0.2
# アイドル(実行中・実行待ちのジョブが 0)。前のテストのジョブが残っていても、1 回分のクロールは
# 終わる長さにする(ポーリング上限 120 秒より短く、ジョブ待ちより長い)。
IDLE_WAIT_TIMEOUT_SECONDS = 120.0
IDLE_POLL_INTERVAL_SECONDS = 0.5
# 検索(`search`・`msearch`)で読む EP(EP-01・09・11 と、EP-02 の最終クロール・文書数)は、書き込みの
# 反映が最大約 1 秒遅れる(OpenSearch の refresh。admin-api-architecture AAA-P-6。Admin API は
# refresh を呼ばない)。反映を待つ上限と間隔。
READ_LAG_TIMEOUT_SECONDS = 10.0
READ_LAG_POLL_INTERVAL_SECONDS = 0.3
# TTL の経過を待つ。経過の判定は秒単位(HTTP の `Date`)なので、余裕を足して、判定の直後の削除で
# 確実に期限切れになるようにする。上限は、TTL に足す分(最初の確認までの遅れ)。
EXPIRY_MARGIN_SECONDS = 2.0
EXPIRY_WAIT_EXTRA_SECONDS = 30.0
EXPIRY_POLL_INTERVAL_SECONDS = 1.0
# 停止したサービスが再び healthy になるまで。OpenSearch の停止後は、Crawler・Indexer が
# 接続できるようになるまで最大約 3 分かかる(起動時の回復)。
SERVICE_RECOVERY_TIMEOUT_SECONDS = 300.0
SERVICE_RECOVERY_POLL_INTERVAL_SECONDS = 2.0
# コンテナが healthy になった後、Admin API から見て各コンポーネントが `normal` に戻るまで(api が
# 接続を張り直す分)。
COMPONENT_RECOVERY_TIMEOUT_SECONDS = 60.0
COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS = 1.0

TERMINAL_JOB_STATUSES = frozenset({"succeeded", "partially_succeeded", "failed", "cancelled"})


# --- ID ---


def unique_id(prefix: str) -> str:
    """テストごとに一意な ID。前のテスト・前の実行のデータと干渉しない。

    `source_id` の文字種(半角英数字で始まり、半角英数字・`.`・`_`・`-` だけ。crawler-api 3.2)を
    満たす。
    """
    safe_prefix = re.sub(r"[^A-Za-z0-9]+", "-", prefix).strip("-").lower()[:40]
    return f"it-{safe_prefix}-{uuid.uuid4().hex[:10]}"


def compute_document_id(source_id: str, external_id: str) -> str:
    """`document_id` の独立実装(interface 5.2)。

    SHA-256(`source_id` + NUL + `external_id`) の小文字 16 進。`external_id` はハッシュの前に
    NFC へ正規化し、`\\` を `/` に統一する。FileSystem Connector の `external_id` は、`root` からの
    相対パス(例 `nested/sample-nested.txt`)。
    """
    normalized = unicodedata.normalize("NFC", external_id).replace("\\", "/")
    return hashlib.sha256(f"{source_id}\0{normalized}".encode()).hexdigest()


def parse_instant(value: str) -> datetime:
    """Admin API・OpenSearch の ISO 8601(`Z` 終わり)を、タイムゾーンつきの日時にする。"""
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def format_instant(value: datetime) -> str:
    """直接書き込む記録の日時。Crawler が書く形(UTC・ミリ秒・`Z` 終わり)に合わせる。"""
    utc_value = value.astimezone(UTC)
    return utc_value.strftime("%Y-%m-%dT%H:%M:%S.") + f"{utc_value.microsecond // 1000:03d}Z"


# --- 応答の検査 ---


def observed(label: str, value: object) -> None:
    """設計が複数の値を許す箇所や実機で初めて分かった値を、結果ログに残す(`-rP` で出る)。"""
    print(f"[observed] {label}: {value}")


def expect_json(response: httpx.Response, expected_status: int) -> Any:
    """ステータスコードを検査して、JSON を返す。違えば、応答本文つきで失敗させる。"""
    assert response.status_code == expected_status, (
        f"{response.request.method} {response.request.url.path} returned "
        f"{response.status_code} (expected {expected_status}): {response.text[:500]}"
    )
    return response.json()


def expect_error(
    response: httpx.Response,
    expected_status: int,
    expected_code: str,
    *,
    expected_retryable: bool | None = None,
) -> dict[str, Any]:
    """共通のエラー形式(admin-api 2.3・A 5.2。`error` に `code`・`message`・`retryable`)を検査する。

    `error` オブジェクトを返す(`details` の検査は、呼び出し側が行う)。
    """
    body = expect_json(response, expected_status)
    error = body.get("error")
    assert isinstance(error, dict), f"the error body must have an 'error' object: {body}"
    assert error.get("code") == expected_code, f"error code must be {expected_code}: {body}"
    assert set(error) >= {"code", "message", "retryable"}, f"error must have the 3 keys: {body}"
    if expected_retryable is not None:
        assert error["retryable"] is expected_retryable, (
            f"retryable must be {expected_retryable}: {body}"
        )
    return dict(error)


# --- 待ち ---


def poll_until[T](
    fetch: Callable[[], T],
    is_done: Callable[[T], bool],
    *,
    timeout_secs: float,
    poll_interval_secs: float,
    what: str,
) -> T:
    """`fetch` の結果が `is_done` を満たすまで、一定の間隔で繰り返す。上限を超えたら失敗させる。

    sleep だけで待たない(固定の待ちは、遅い環境で落ち、速い環境で時間を浪費するため)。
    最初に 1 回確認してから待つので、すでに条件を満たしていれば待たない。
    """
    deadline = time.monotonic() + timeout_secs
    while True:
        value = fetch()
        if is_done(value):
            return value
        if time.monotonic() >= deadline:
            raise AssertionError(
                f"{what} did not happen within {timeout_secs}s "
                f"(polling every {poll_interval_secs}s). last state: {value}"
            )
        time.sleep(poll_interval_secs)


def wait_for_job_terminal(api: "AdminApi", job_id: str) -> dict[str, Any]:
    """EP-10 のジョブが終端状態になるのを待つ。応答本文(ジョブ詳細)を返す。"""
    return poll_until(
        lambda: expect_json(api.get_job(job_id), 200),
        lambda job: job["status"] in TERMINAL_JOB_STATUSES,
        timeout_secs=JOB_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=JOB_POLL_INTERVAL_SECONDS,
        what=f"job {job_id} reaching a terminal state",
    )


def wait_for_job_running(api: "AdminApi", job_id: str) -> dict[str, Any]:
    """EP-10 のジョブが `running` になるのを待つ(取消・競合の操作の前に、窓が開いたことを観測する)。

    すでに終端になっていたら、窓が閉じたことが分かるメッセージで失敗させる(待ち続けない)。
    """
    job = poll_until(
        lambda: expect_json(api.get_job(job_id), 200),
        lambda job: job["status"] == "running" or job["status"] in TERMINAL_JOB_STATUSES,
        timeout_secs=RUNNING_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=RUNNING_POLL_INTERVAL_SECONDS,
        what=f"job {job_id} becoming running",
    )
    assert job["status"] == "running", (
        f"job {job_id} was already {job['status']} when first observed; the running window "
        f"(the Crawler polling interval) was missed: failure_reason={job.get('failure_reason')}"
    )
    return job


def wait_for_lock_released(opensearch: "OpenSearchProbe", source_id: str) -> None:
    """ロック文書 `lock-{source_id}` が消えるのを待つ。

    ロックの解放は、ジョブ記録が終端になった**後**に Job Runner が行う(最終状態の記録の後。
    crawler-architecture 4.5)。ジョブの完了を確認した直後は、まだ残っていることがあるため、待つ。
    """
    poll_until(
        lambda: opensearch.fetch_lock(source_id),
        lambda lock: lock is None,
        timeout_secs=LOCK_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=LOCK_POLL_INTERVAL_SECONDS,
        what=f"the lock of {source_id} being released",
    )


def wait_for_source_listing(
    api: "AdminApi", is_ready: Callable[[dict[str, Any]], bool], *, what: str
) -> dict[str, Any]:
    """EP-01 の応答が `is_ready` を満たすまで待つ(検索で読むため、書き込みの反映が遅れる)。"""
    return poll_until(
        lambda: expect_json(api.list_sources(), 200),
        is_ready,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what=what,
    )


def wait_for_source_detail(
    api: "AdminApi", source_id: str, is_ready: Callable[[dict[str, Any]], bool], *, what: str
) -> dict[str, Any]:
    """EP-02 の応答が `is_ready` を満たすまで待つ(最終クロール・文書数は検索で読むため遅れる)。"""
    return poll_until(
        lambda: expect_json(api.get_source(source_id), 200),
        is_ready,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what=what,
    )


def find_source_row(listing: dict[str, Any], source_id: str) -> dict[str, Any] | None:
    """EP-01 の応答から、`source_id` の行を探す(なければ None)。"""
    return next((item for item in listing["items"] if item["source_id"] == source_id), None)


def wait_for_source_row(
    api: "AdminApi", source_id: str, is_ready: Callable[[dict[str, Any]], bool], *, what: str
) -> dict[str, Any]:
    """EP-01 の `source_id` の行が `is_ready` を満たすまで待って返す(検索で読むので遅れる)。"""
    listing = wait_for_source_listing(
        api,
        lambda body: (row := find_source_row(body, source_id)) is not None and is_ready(row),
        what=what,
    )
    row = find_source_row(listing, source_id)
    assert row is not None
    return row


def wait_for_job_list(
    api: "AdminApi", is_ready: Callable[[dict[str, Any]], bool], *, what: str, **query: str | int
) -> dict[str, Any]:
    """EP-09 の応答が `is_ready` を満たすまで待つ(検索で読むため、書き込みの反映が遅れる)。"""
    return poll_until(
        lambda: expect_json(api.list_jobs(**query), 200),
        is_ready,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what=what,
    )


def wait_for_document_list(
    api: "AdminApi",
    source_id: str,
    is_ready: Callable[[dict[str, Any]], bool],
    *,
    what: str,
    **query: str | int,
) -> dict[str, Any]:
    """EP-11 の応答が `is_ready` を満たすまで待つ(検索で読むため、書き込みの反映が遅れる)。"""
    return poll_until(
        lambda: expect_json(api.list_documents(source_id, **query), 200),
        is_ready,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what=what,
    )


def wait_for_finish_notice_started(opensearch: "OpenSearchProbe", job_id: str) -> dict[str, Any]:
    """ジョブ記録に `finish_notice.send_started_at` が記録されるのを待つ(終了通知の送信の開始)。

    これ以降の取消は、Indexer の削除を止めない(crawler-architecture 4.7)。その後 Crawler は、
    削除結果をポーリングする間(間隔 10 秒)ロックを持つので、取消・競合の操作はその窓で行う。
    ジョブ記録は ID 指定で直接読む(検索ではないので反映の遅れがない)。すでに終端なら、窓を
    見逃したことが分かるメッセージで失敗させる(待ち続けない)。
    """

    def has_started_sending(record: dict[str, Any] | None) -> bool:
        if record is None:
            return False
        notice = record.get("finish_notice") or {}
        return notice.get("send_started_at") is not None or record["status"] in (
            TERMINAL_JOB_STATUSES
        )

    record = poll_until(
        lambda: opensearch.fetch_job(job_id),
        has_started_sending,
        timeout_secs=RUNNING_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=RUNNING_POLL_INTERVAL_SECONDS,
        what=f"job {job_id} starting to send the finish notice",
    )
    assert record["status"] not in TERMINAL_JOB_STATUSES, (
        f"job {job_id} was already {record['status']} when first observed; the window after the "
        f"finish notice (the Crawler polling interval) was missed: "
        f"failure_reason={record.get('failure_reason')}"
    )
    return record


def wait_until_expired(api: "AdminApi", last_seen_at: datetime, ttl_seconds: int) -> None:
    """`last_seen_at + TTL` が過ぎるまで待つ(実時間が過ぎるのを待つ。上限つきのポーリング)。

    現在時刻は api の応答の `Date` から読む。`last_seen_at` を決めた Crawler・判定する Indexer と
    同じ Docker の時計なので、ホストの時計がずれていても結果が変わらない。
    """
    expiry_at = last_seen_at + timedelta(seconds=ttl_seconds + EXPIRY_MARGIN_SECONDS)
    poll_until(
        api.server_now,
        lambda now: now > expiry_at,
        timeout_secs=ttl_seconds + EXPIRY_WAIT_EXTRA_SECONDS,
        poll_interval_secs=EXPIRY_POLL_INTERVAL_SECONDS,
        what=f"the TTL ({ttl_seconds}s) of last_seen_at={last_seen_at.isoformat()} passing",
    )


def wait_for_idle(api: "AdminApi") -> dict[str, Any]:
    """実行中・実行待ちのジョブが 0 になるのを待つ(EP-09 `status=active` の `total`)。

    Job Runner は直列なので、前のテストのジョブが残っていると、次のテストの実行の窓を乱す。
    """

    unavailable_count = 0

    def fetch_active_jobs() -> dict[str, Any]:
        nonlocal unavailable_count
        response = api.list_jobs(status="active")
        # 5 MiB 級の文書を読んだ直後は、OpenSearch のヒープが埋まって 429 由来の 503 になりうる。
        # その負荷をかける実行(HEAVY・MEASURE)のときだけ、アイドルの確認の失敗にせず回復を待つ。
        # 通常の実行では 503 を許さず、そのまま失敗にする。
        if is_unavailable_response(response) and is_heavy_or_measure_enabled():
            unavailable_count += 1
            # 続けば、観測した回数と最後の状態つきで上限の超過になる。
            return {
                "total": None,
                "unavailable": response.text[:200],
                "unavailable_count": unavailable_count,
            }
        jobs = dict(expect_json(response, 200))
        if unavailable_count > 0:
            jobs["unavailable_count"] = unavailable_count
        return jobs

    return poll_until(
        fetch_active_jobs,
        lambda jobs: jobs["total"] == 0,
        timeout_secs=IDLE_WAIT_TIMEOUT_SECONDS,
        poll_interval_secs=IDLE_POLL_INTERVAL_SECONDS,
        what="no running or queued jobs",
    )


def fetch_component_states(api: "AdminApi") -> dict[str, dict[str, Any]]:
    """EP-13 の `components[]` を、`id` で引ける形にして返す(各要素は `state`・`reason` など)。"""
    body = expect_json(api.dashboard(), 200)
    return {component["id"]: component for component in body["components"]}


def wait_for_components_normal(
    api: "AdminApi", component_ids: Iterable[str]
) -> dict[str, dict[str, Any]]:
    """EP-13 で、指定したコンポーネントがすべて `normal` になるのを待つ(上限つき)。

    コンテナが healthy でも、api の接続の張り直しなどで、少しの間 `abnormal` に見えることがある。
    """
    expected_ids = tuple(component_ids)
    return poll_until(
        lambda: fetch_component_states(api),
        lambda states: all(
            states[component_id]["state"] == "normal" for component_id in expected_ids
        ),
        timeout_secs=COMPONENT_RECOVERY_TIMEOUT_SECONDS,
        poll_interval_secs=COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
        what=f"EP-13 showing {', '.join(expected_ids)} as normal",
    )


# --- Admin API の HTTP クライアント ---


class AdminApi:
    """Admin API(admin-api 1.1 の EP-01〜15)と `/healthz` のクライアント。応答は検査せずに返す。

    クエリは、渡した名前をそのまま送る(未知のクエリの 400 を確認できるよう、ここでは検証しない)。
    """

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def healthz(self) -> httpx.Response:
        return self._client.get("/healthz")

    def server_now(self) -> datetime:
        """api の時計での現在時刻(`/healthz` の応答の `Date`。秒単位)。"""
        response = self._client.get("/healthz")
        return parsedate_to_datetime(response.headers["date"])

    def openapi_json(self) -> httpx.Response:
        """`OPENAPI_ENABLED` が既定(無効)のとき 404 になる。"""
        return self._client.get(f"{ADMIN_API_PREFIX}/openapi.json")

    # --- sources(EP-01〜05) ---

    def list_sources(self) -> httpx.Response:
        return self._client.get(f"{ADMIN_API_PREFIX}/sources")

    def get_source(self, source_id: str) -> httpx.Response:
        return self._client.get(f"{ADMIN_API_PREFIX}/sources/{source_id}")

    def register_source(self, body: dict[str, Any]) -> httpx.Response:
        return self._client.post(f"{ADMIN_API_PREFIX}/sources", json=body)

    def update_source(self, source_id: str, body: dict[str, Any]) -> httpx.Response:
        return self._client.put(f"{ADMIN_API_PREFIX}/sources/{source_id}", json=body)

    def start_source_delete(self, source_id: str, rerun_of: str | None = None) -> httpx.Response:
        """`rerun_of` は削除の再実行のとき、再実行する(失敗した)削除ジョブの ID を渡す(B 3.5)。

        None なら初回の削除で、クエリを付けない(`rerun_of` ありと違い、状態は検証されない)。
        """
        params = None if rerun_of is None else {"rerun_of": rerun_of}
        return self._client.post(
            f"{ADMIN_API_PREFIX}/sources/{source_id}/delete-jobs", params=params
        )

    # --- クロール操作(EP-06〜08) ---

    def start_crawl(self, source_id: str, body: dict[str, Any] | None = None) -> httpx.Response:
        """`body` が None なら本文なし(`{}` と同じ。`force_delete`・`rewrite_mode` は false)。"""
        return self._client.post(f"{ADMIN_API_PREFIX}/sources/{source_id}/crawl-jobs", json=body)

    def cancel_job(self, job_id: str) -> httpx.Response:
        return self._client.post(f"{ADMIN_API_PREFIX}/jobs/{job_id}/cancel")

    def release_lock(self, source_id: str) -> httpx.Response:
        return self._client.delete(f"{ADMIN_API_PREFIX}/sources/{source_id}/lock")

    # --- jobs(EP-09・10) ---

    def list_jobs(self, **query: str | int) -> httpx.Response:
        """クエリ: `source_id`・`status`(`active` を含む)・`page`・`items_per_page`・`sort`。"""
        return self._client.get(f"{ADMIN_API_PREFIX}/jobs", params=query)

    def get_job(self, job_id: str) -> httpx.Response:
        return self._client.get(f"{ADMIN_API_PREFIX}/jobs/{job_id}")

    # --- documents・opensearch・dashboard・meta(EP-11〜14) ---

    def list_documents(self, source_id: str, **query: str | int) -> httpx.Response:
        """クエリ: `tab`・`page`・`items_per_page`・`sort`。"""
        return self._client.get(f"{ADMIN_API_PREFIX}/sources/{source_id}/documents", params=query)

    def opensearch_cluster(self) -> httpx.Response:
        return self._client.get(f"{ADMIN_API_PREFIX}/opensearch/cluster")

    def opensearch_request(self, body: dict[str, Any]) -> httpx.Response:
        """EP-15。`body` は検証せずそのまま送る(不正な `method`・`path` の 400 を確認するため)。"""
        return self._client.post(f"{ADMIN_API_PREFIX}/opensearch/request", json=body)

    def dashboard(self) -> httpx.Response:
        return self._client.get(f"{ADMIN_API_PREFIX}/dashboard")

    def meta(self) -> httpx.Response:
        return self._client.get(f"{ADMIN_API_PREFIX}/meta")


# --- Search API の HTTP クライアント ---


class SearchApi:
    """Search API(SEP-01〜03)のクライアント。応答は検査せずに返す。

    `AdminApi` と同じ `api`(`/api/search/v1`)を呼ぶ。入力検証の確認ができるよう、値は検証せず
    に送る。
    """

    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def search_documents(
        self,
        *,
        q: str | None = None,
        source_ids: Iterable[str] = (),
        limit: int | str | None = None,
        offset: int | str | None = None,
        extra_query: Iterable[tuple[str, str]] = (),
    ) -> httpx.Response:
        """SEP-01。`source_ids` は繰り返しの形(`source_ids=a&source_ids=b`)で送る。

        `extra_query` は、未知のパラメータなどをそのまま足すための口。
        """
        params: list[tuple[str, str | int]] = []
        if q is not None:
            params.append(("q", q))
        params.extend(("source_ids", source_id) for source_id in source_ids)
        if limit is not None:
            params.append(("limit", limit))
        if offset is not None:
            params.append(("offset", offset))
        params.extend(extra_query)
        return self._client.get(f"{SEARCH_API_PREFIX}/documents", params=params)

    def fetch_document(
        self,
        document_id: str,
        *,
        offset: int | str | None = None,
        max_length: int | str | None = None,
    ) -> httpx.Response:
        """SEP-02。`document_id` は検証せずにパスへ入れる(大文字などの 400 を確認するため)。"""
        params: dict[str, str | int] = {}
        if offset is not None:
            params["offset"] = offset
        if max_length is not None:
            params["max_length"] = max_length
        return self._client.get(f"{SEARCH_API_PREFIX}/documents/{document_id}", params=params)

    def list_sources(self) -> httpx.Response:
        """SEP-03。"""
        return self._client.get(f"{SEARCH_API_PREFIX}/sources")


# SEP-01 の応答と `items[]` のキー(search-api 3.4。項目は省略せず `null`)。
SEARCH_RESPONSE_KEYS = {"items", "total", "limit", "offset"}
SEARCH_ITEM_KEYS = {
    "document_id",
    "source_id",
    "title",
    "digest",
    "summary",
    "url",
    "path",
    "index_status",
    "source_updated_at",
    "score",
}


def search_body(search_api: SearchApi, **query: Any) -> dict[str, Any]:
    """SEP-01 を呼び、200 の本文を返す(キーはすべて S 3.4 のとおりであることも確かめる)。"""
    body = expect_json(search_api.search_documents(**query), 200)
    assert set(body) == SEARCH_RESPONSE_KEYS, f"the SEP-01 body must have 4 keys: {set(body)}"
    for item in body["items"]:
        assert set(item) == SEARCH_ITEM_KEYS, f"an item must have the 10 keys: {set(item)}"
    return dict(body)


def hit_ids(body: dict[str, Any]) -> list[str]:
    return [item["document_id"] for item in body["items"]]


# --- OpenSearch の直接検証 ---


STATS_429_PAUSE_SECONDS = 2.0
STATS_429_RETRIES = 30


@dataclass(frozen=True)
class OpenSearchRejectionCounters:
    """OpenSearch が数える累計(再試行の途中の 429 も含む。アプリのログには出ない)。"""

    search_rejected: int
    breaker_tripped: int
    http_total_opened: int


class OpenSearchProbe:
    """OpenSearch の REST API を直接**読む**検証用クライアント(opensearch-py は使わない)。

    Admin API が読んだ実データを、api を経由せずに読んで、独立に計算した期待値と照合するために使う。
    書き込みは、実 Crawler に作らせられない前提(スキップ記録・孤児ロック)の 2 つだけ(`write_*`)。
    検索・件数の確認の前には必ず `_refresh` する(refresh 前は新しい書き込みが見えないため)。
    ID 指定の取得(GET)は refresh なしで最新が読める。
    """

    # `search` の 1 回の取得上限(件)。テストのデータは、これより十分少ない。
    SEARCH_PAGE_SIZE = 100

    def __init__(self, base_url: str) -> None:
        self._http = httpx.Client(base_url=base_url, timeout=30.0)

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "OpenSearchProbe":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def refresh(self, index: str) -> None:
        response = self._http.post(f"/{index}/_refresh")
        assert response.status_code == 200, f"refresh {index} failed: {response.text[:300]}"

    def search(
        self, index: str, query: dict[str, Any], *, size: int = SEARCH_PAGE_SIZE
    ) -> list[dict[str, Any]]:
        self.refresh(index)
        response = self._http.post(f"/{index}/_search", json={"query": query, "size": size})
        assert response.status_code == 200, f"search {index} failed: {response.text[:300]}"
        return list(response.json()["hits"]["hits"])

    def search_with_body(self, index: str, body: dict[str, Any]) -> dict[str, Any]:
        """検索の本文をそのまま渡す(集計など。EP-15 の応答との照合用)。応答本文全体を返す。"""
        self.refresh(index)
        response = self._http.post(f"/{index}/_search", json=body)
        assert response.status_code == 200, f"search {index} failed: {response.text[:300]}"
        return dict(response.json())

    def version(self) -> str:
        """OpenSearch 本体の版(`GET /` の `version.number`)。"""
        response = self._http.get("/")
        assert response.status_code == 200, f"GET / failed: {response.text[:300]}"
        return str(response.json()["version"]["number"])

    def plugin_versions(self) -> dict[str, str]:
        """入っているプラグインの名前 → 版(`_cat/plugins`。ノードが 1 つなので重複しない)。"""
        response = self._http.get("/_cat/plugins", params={"format": "json"})
        assert response.status_code == 200, f"_cat/plugins failed: {response.text[:300]}"
        return {row["component"]: row["version"] for row in response.json()}

    def analyze(self, index: str, field: str, text: str) -> list[str]:
        """`field` のアナライザ(マッピングが参照するもの)で `text` を解析した語。"""
        response = self._http.post(f"/{index}/_analyze", json={"field": field, "text": text})
        assert response.status_code == 200, f"analyze {field} failed: {response.text[:300]}"
        return [token["token"] for token in response.json()["tokens"]]

    def index_exists(self, index: str) -> bool:
        """索引があるか(`HEAD /{index}`)。EP-15 が拒否したメソッドの未到達の確認に使う。"""
        response = self._http.head(f"/{index}")
        assert response.status_code in (200, 404), f"HEAD {index} failed: {response.status_code}"
        return response.status_code == 200

    def total_flushes(self) -> int:
        """全索引の flush の累計回数(`_all/_stats/flush`)。`GET /_flush` の副作用の観測に使う。"""
        response = self._http.get("/_all/_stats/flush")
        assert response.status_code == 200, f"stats failed: {response.text[:300]}"
        return int(response.json()["_all"]["total"]["flush"]["total"])

    def count(self, index: str, query: dict[str, Any]) -> int:
        self.refresh(index)
        response = self._http.post(f"/{index}/_count", json={"query": query})
        assert response.status_code == 200, f"count {index} failed: {response.text[:300]}"
        return int(response.json()["count"])

    def fetch(self, index: str, record_id: str) -> dict[str, Any] | None:
        """ID で 1 件取得する。なければ None。返すのは `_source` などを含む応答本文。"""
        response = self._http.get(f"/{index}/_doc/{record_id}")
        if response.status_code == 404 and response.json().get("found") is False:
            return None
        assert response.status_code == 200, f"get {index}/{record_id} failed: {response.text[:300]}"
        return dict(response.json())

    def fetch_source(self, index: str, record_id: str) -> dict[str, Any] | None:
        record = self.fetch(index, record_id)
        return None if record is None else dict(record["_source"])

    # --- 検索インデックス(文書) ---

    def source_documents(self, source_id: str) -> list[dict[str, Any]]:
        """`source_id` の索引済み文書(`_id` は `document_id`)。"""
        return self.search(SEARCH_INDEX, {"term": {"source_id": source_id}})

    def count_source_documents(self, source_id: str) -> int:
        return self.count(SEARCH_INDEX, {"term": {"source_id": source_id}})

    # --- loreley-jobs(ジョブ・ロック・スキップ記録・原本サイズ超過記録・メンテナンスフラグ) ---

    def fetch_job(self, job_id: str) -> dict[str, Any] | None:
        return self.fetch_source(JOBS_INDEX, job_id)

    def fetch_lock(self, source_id: str) -> dict[str, Any] | None:
        return self.fetch_source(JOBS_INDEX, f"lock-{source_id}")

    def job_records_of(self, source_id: str) -> list[dict[str, Any]]:
        query = {
            "bool": {
                "filter": [{"term": {"record_type": "job"}}, {"term": {"source_id": source_id}}]
            }
        }
        return self.search(JOBS_INDEX, query)

    def source_ids_with_crawl_jobs(self) -> set[str]:
        """`crawl` のジョブ記録を 1 件以上持つ `source_id`(削除済みのソースの分も含む)。"""
        self.refresh(JOBS_INDEX)
        body = {
            "size": 0,
            "query": {
                "bool": {
                    "filter": [{"term": {"record_type": "job"}}, {"term": {"job_type": "crawl"}}]
                }
            },
            "aggs": {"by_source": {"terms": {"field": "source_id", "size": self.SEARCH_PAGE_SIZE}}},
        }
        response = self._http.post(f"/{JOBS_INDEX}/_search", json=body)
        assert response.status_code == 200, f"aggregate jobs failed: {response.text[:300]}"
        by_source = response.json()["aggregations"]["by_source"]
        assert by_source["sum_other_doc_count"] == 0, (
            f"more than {self.SEARCH_PAGE_SIZE} sources have crawl jobs; the aggregation is cut off"
        )
        return {str(bucket["key"]) for bucket in by_source["buckets"]}

    def oversize_records(self, source_id: str) -> list[dict[str, Any]]:
        """`source_id` の原本サイズ超過記録(ID は `oversize-{source_id}-{document_id}`)。"""
        query = {
            "bool": {
                "filter": [
                    {"term": {"record_type": "oversize"}},
                    {"term": {"source_id": source_id}},
                ]
            }
        }
        return self.search(JOBS_INDEX, query)

    def maintenance_flag_exists(self) -> bool:
        return self.fetch(JOBS_INDEX, MAINTENANCE_RECORD_ID) is not None

    # --- loreley-deletions(Indexer の削除結果) ---

    def fetch_deletion_result(self, job_id: str) -> dict[str, Any] | None:
        """Indexer の削除結果 `deletion_result-{crawl_id}`。Crawler のジョブ ID が `crawl_id`。"""
        return self.fetch_source(DELETIONS_INDEX, f"deletion_result-{job_id}")

    # --- loreley-sources(データソース設定) ---

    def fetch_source_config(self, source_id: str) -> dict[str, Any] | None:
        return self.fetch_source(SOURCES_INDEX, source_id)

    def source_config_records(self) -> list[dict[str, Any]]:
        """登録済みのデータソース設定の全件(`_id`=`source_id` の昇順。検索結果の形)。"""
        hits = self.search(SOURCES_INDEX, {"match_all": {}})
        assert len(hits) < self.SEARCH_PAGE_SIZE, (
            f"{len(hits)} sources reach the search limit {self.SEARCH_PAGE_SIZE}; "
            "the independent computation would skip some of them"
        )
        return sorted(hits, key=lambda hit: hit["_id"])

    # --- クラスタ(EP-12 の独立した期待値。api と同じ引数で `_cat/*`・`_cluster/health` を読む) ---

    def cluster_health(self) -> dict[str, Any]:
        response = self._http.get("/_cluster/health")
        assert response.status_code == 200, f"cluster health failed: {response.text[:300]}"
        return dict(response.json())

    def cat_rows(self, kind: str, columns: str, **extra_params: str) -> list[dict[str, Any]]:
        """`_cat/{kind}`(indices・shards・nodes)の行。値は文字列のまま(api と同じく JSON 形式)。"""
        response = self._http.get(
            f"/_cat/{kind}",
            params={"format": "json", "h": columns, "bytes": "b", **extra_params},
        )
        assert response.status_code == 200, f"cat {kind} failed: {response.text[:300]}"
        return list(response.json())

    def rejection_counters(self) -> "OpenSearchRejectionCounters":
        """全ノードの拒否・接続の累計(`_nodes/stats/thread_pool,breaker,http`。読み取りだけ)。

        429 の裏付けと、接続の作り直しの観測に使う(長文・実測のテスト。support.py の
        `RejectionObserver`)。
        """
        response = self._http.get("/_nodes/stats/thread_pool,breaker,http")
        for _ in range(STATS_429_RETRIES):
            if response.status_code != 429:
                break
            # 統計の読み取りも、ヒープが埋まっている間は 429(サーキットブレーカ)になる。
            time.sleep(STATS_429_PAUSE_SECONDS)
            response = self._http.get("/_nodes/stats/thread_pool,breaker,http")
        assert response.status_code == 200, f"node stats failed: {response.text[:300]}"
        nodes = response.json()["nodes"].values()
        return OpenSearchRejectionCounters(
            search_rejected=sum(node["thread_pool"]["search"]["rejected"] for node in nodes),
            breaker_tripped=sum(
                breaker["tripped"] for node in nodes for breaker in node["breakers"].values()
            ),
            http_total_opened=sum(node["http"]["total_opened"] for node in nodes),
        )

    # --- 前提作りのための直接書き込み ---
    # 検索インデックス・`loreley-jobs` の書き込み手は本来 Indexer・Crawler だけ(admin-api 1.1)。
    # 次の 2 つは、実 Crawler に作らせられない状態を作るための前提作りだけで、判定は Admin API と
    # 実 Crawler の応答で行う(Crawler の結合テストの `force_last_seen_at` が前例)。形式は
    # crawler-architecture 3.3.3・5.1 と、実 Crawler が書いた実物の記録に合わせる。

    def write_skip_record(
        self,
        *,
        source_id: str,
        document_id: str,
        external_id: str,
        stage: str,
        reason: str,
        attempts: int,
        consecutive_skips: int,
        first_skipped_at: datetime,
        last_skipped_at: datetime,
        last_job_id: str,
    ) -> None:
        """スキップ記録 `skip-{source_id}-{document_id}`(crawler-architecture 3.3.3)を作る。

        実 Crawler がスキップを記録するには、取得の失敗(権限エラーなど)を起こす必要がある。
        macOS の bind mount で確実に起こせないため、記録だけを直接書く(AIT-41)。
        """
        self._create_job_index_record(
            f"skip-{source_id}-{document_id}",
            {
                "record_type": "skip",
                "source_id": source_id,
                "document_id": document_id,
                "external_id": external_id,
                "stage": stage,
                "reason": reason,
                "attempts": attempts,
                "consecutive_skips": consecutive_skips,
                "first_skipped_at": format_instant(first_skipped_at),
                "last_skipped_at": format_instant(last_skipped_at),
                "last_job_id": last_job_id,
            },
        )

    def write_lock_record(
        self,
        *,
        source_id: str,
        owner: str,
        job_id: str,
        acquired_at: datetime,
        lease_expires_at: datetime,
        heartbeat_at: datetime,
    ) -> None:
        """ロック文書 `lock-{source_id}`(crawler-architecture 5.1)を作る。

        孤児ロック(ジョブが終端なのにロックだけが残る状態)は、Crawler の異常終了などでしか生じない。
        Crawler は起動時の回復で自分のロックを消すため、実 Crawler には作らせられない(AIT-51)。
        """
        self._create_job_index_record(
            f"lock-{source_id}",
            {
                "record_type": "lock",
                "source_id": source_id,
                "owner": owner,
                "job_id": job_id,
                "lease_expires_at": format_instant(lease_expires_at),
                "heartbeat_at": format_instant(heartbeat_at),
                "acquired_at": format_instant(acquired_at),
            },
        )

    def _create_job_index_record(self, record_id: str, body: dict[str, Any]) -> None:
        """`loreley-jobs` に作る(あれば失敗する。`source_id` は一意なので衝突しない)。"""
        response = self._http.put(
            f"/{JOBS_INDEX}/_create/{record_id}", params={"refresh": "true"}, json=body
        )
        assert response.status_code == 201, f"create {record_id} failed: {response.text[:300]}"


# --- 検索インデックスへの合成文書の直接書き込み(Search の結合テスト用) ---
# 検索インデックスの書き手は本来 Indexer だけ(admin-api 1.1)。結合テスト用の compose は原本の上限が
# 64 KiB で、5 MiB 級・`extract_failed`・日付なし・句読点なしの連続などの文書を、実パイプラインでは
# 作れない(search-api-architecture 13.3)。そこで、検索インデックスのエイリアス経由で合成文書を書く。
# 書き込みの範囲が広い(10,001 件以上)ので、次の安全条件を満たすときだけ書く(fail-closed。
# 確認できなければ書かずに失敗する。skip にしない)。
#   1. 接続先が `loreley-it` の compose プロジェクトの OpenSearch である
#      (`SyntheticDocumentWriter` の構築時に確認する。確認できなければ構築に失敗し、
#      書き込みの口は作られない)
#   2. `source_id` は `it-search-` で始まり、実行ごとに一意(`new_source_id`)
#   3. 削除は、その実行で自分が作った `source_id` との完全一致(`term`)だけ。前方一致・
#      ワイルドカード・全件削除の口は持たない
#   4. 削除後に refresh し、その `source_id` の残存件数が 0 であることを確認する
#      (各テストの `finally` と、セッションの最後の `cleanup_all`)
#   5. 書き込み先は検索インデックスのエイリアスだけ(`/{alias}/_bulk`。ジョブ・データソース・
#      削除記録の索引には書かない)
#   6. 文書は Bulk(`_bulk`)で書く

SYNTHETIC_SOURCE_ID_PREFIX = "it-search-"
# Bulk の 1 リクエストの文書数。10,001 件を 1 回で送ると本文が大きくなり、Docker のメモリ(約 4 GB)を
# 圧迫するので分ける。
BULK_CHUNK_SIZE = 1000
# Bulk の 1 リクエストの本文の上限(バイト)。5 MiB 級の文書を何件も 1 回で送ると、OpenSearch の
# `http.max_content_length`(既定 100 MB)を超え、ヒープも圧迫する。1 件が上限を超えるときは、
# その 1 件だけで送る。
BULK_CHUNK_MAX_BYTES = 16 * 1024 * 1024
SYNTHETIC_HTTP_TIMEOUT_SECONDS = 300.0
# 429 のときの待ちと回数(合計で約 1 分)。
WRITER_429_PAUSE_SECONDS = 3.0
WRITER_429_RETRIES = 20
# OpenSearch コンテナが公開するポートの、コンテナ側。
OPENSEARCH_CONTAINER_PORT = "9200/tcp"
# `localhost` は許さない。`::1` に解決され、同じポートを使う別のプロセスへ書くおそれがある
# (compose は 127.0.0.1 だけに publish するので、`localhost` を許す理由もない)。
OPENSEARCH_HOST = "127.0.0.1"


class SyntheticWriteRefusedError(AssertionError):
    """合成文書の書き込みの安全条件を満たせない(または確認できない)。書かずに失敗させる。"""


def _docker_output(arguments: list[str]) -> str:
    """`docker` を引数リストで実行して標準出力を返す(shell は使わない)。失敗は安全条件の失敗。"""
    try:
        result = subprocess.run(
            ["docker", *arguments],
            capture_output=True,
            text=True,
            timeout=DOCKER_INSPECT_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise SyntheticWriteRefusedError(
            f"docker を実行できないため、接続先が {COMPOSE_PROJECT_NAME} の OpenSearch かを"
            f"確認できません(合成文書は書きません): {error!r}"
        ) from error
    if result.returncode != 0:
        raise SyntheticWriteRefusedError(
            f"docker {' '.join(arguments[:2])} が失敗したため、接続先を確認できません"
            f"(合成文書は書きません): {result.stderr[-300:]}"
        )
    return result.stdout.strip()


def verify_loreley_it_opensearch(opensearch_url: str) -> str:
    """接続先が `loreley-it` の compose プロジェクトの OpenSearch であることを確認する。

    次をすべて満たすときだけ通る。満たさない・確認できないときは `SyntheticWriteRefusedError`。
      - URL が `http` で、ホストが 127.0.0.1(compose は 127.0.0.1 だけに publish する。
        `localhost` は別のプロセスに解決されうるので拒否する)
      - `com.docker.compose.project=loreley-it` かつ `com.docker.compose.service=opensearch` の、
        実行中のコンテナがちょうど 1 つあり、`inspect` でもラベルが同じ
      - そのコンテナが、ホストの 127.0.0.1 の接続先ポートを、コンテナの 9200 に publish している
        (別プロジェクトの OpenSearch・Fess など、同じポートを使う別の相手には届かない)
      - 接続先の `GET /` の `name`(ノード名)が、そのコンテナのホスト名と一致する(compose は
        `node.name` を指定しないので、OpenSearch のノード名はコンテナのホスト名になる。接続先が
        そのコンテナの OpenSearch であることを、応答の側からも確かめる)
      - 検索インデックスのエイリアスが、ちょうど 1 つの索引を指している(書き込み先が曖昧にならない)
    エイリアスが指す実体の索引名を返す。
    """
    parsed = urlsplit(opensearch_url)
    port = parsed.port
    if parsed.scheme != "http" or parsed.hostname != OPENSEARCH_HOST or port is None:
        raise SyntheticWriteRefusedError(
            f"LORELEY_IT_OPENSEARCH_URL={opensearch_url!r} は、{OPENSEARCH_HOST} のポートつき "
            "http の URL ではありません(localhost・他のホスト・https は拒否します。"
            "合成文書は書きません)"
        )

    container_ids = _docker_output(
        [
            "ps",
            "--filter",
            f"label=com.docker.compose.project={COMPOSE_PROJECT_NAME}",
            "--filter",
            "label=com.docker.compose.service=opensearch",
            "--filter",
            "status=running",
            "--format",
            "{{.ID}}",
        ]
    ).split()
    if len(container_ids) != 1:
        raise SyntheticWriteRefusedError(
            f"実行中の {COMPOSE_PROJECT_NAME} の opensearch コンテナがちょうど 1 つではありません"
            f"({len(container_ids)} 個。合成文書は書きません)"
        )
    container = json.loads(_docker_output(["inspect", "--format", "{{json .}}", container_ids[0]]))
    labels = container["Config"]["Labels"] or {}
    if (
        labels.get("com.docker.compose.project") != COMPOSE_PROJECT_NAME
        or labels.get("com.docker.compose.service") != "opensearch"
    ):
        raise SyntheticWriteRefusedError(
            f"コンテナのラベルが project={COMPOSE_PROJECT_NAME}・service=opensearch ではありません"
            "(合成文書は書きません)"
        )
    bindings = (container["NetworkSettings"]["Ports"] or {}).get(OPENSEARCH_CONTAINER_PORT) or []
    if not any(
        binding.get("HostIp") == OPENSEARCH_HOST and binding.get("HostPort") == str(port)
        for binding in bindings
    ):
        raise SyntheticWriteRefusedError(
            f"{COMPOSE_PROJECT_NAME} の opensearch は {OPENSEARCH_HOST}:{port} に publish されて"
            f"いません(publish: {bindings}。接続先は別の相手の可能性があります。"
            "合成文書は書きません)"
        )

    try:
        root = httpx.get(f"{opensearch_url}/", timeout=10.0)
        root_body = root.json()
    except (httpx.HTTPError, ValueError) as error:
        raise SyntheticWriteRefusedError(
            f"接続先の OpenSearch のルート(GET /)を読めません({type(error).__name__}。"
            "合成文書は書きません)"
        ) from error
    node_name = (
        root_body.get("name") if root.status_code == 200 and isinstance(root_body, dict) else None
    )
    if node_name != container["Config"]["Hostname"]:
        raise SyntheticWriteRefusedError(
            f"接続先の OpenSearch のノード名 {node_name!r} が、{COMPOSE_PROJECT_NAME} の "
            f"opensearch コンテナのホスト名 {container['Config']['Hostname']!r} と一致しません"
            "(接続先は別の相手の可能性があります。合成文書は書きません)"
        )

    try:
        response = httpx.get(f"{opensearch_url}/_alias/{SEARCH_INDEX}", timeout=10.0)
        alias_body = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise SyntheticWriteRefusedError(
            f"エイリアス {SEARCH_INDEX} を読めません({type(error).__name__}。合成文書は書きません)"
        ) from error
    if response.status_code != 200 or not isinstance(alias_body, dict) or len(alias_body) != 1:
        raise SyntheticWriteRefusedError(
            f"エイリアス {SEARCH_INDEX} がちょうど 1 つの索引を指していません"
            f"({response.status_code} {response.text[:200]}。合成文書は書きません)"
        )
    return next(iter(alias_body))


@dataclass(frozen=True)
class SyntheticDocument:
    """Indexer が書く検索インデックスの文書(`build_source`)と同じ形の、合成文書 1 件。

    `content=None` は `extract_failed`(本文・本文ハッシュ・要約を書かない)。
    `source_updated_at=None` は項目を書かない(Indexer も、更新日時がない文書には書かない。欠落の
    文書を作って並びの末尾を確かめる)。
    `external_id` は `document_id` の元(`SourceDirectory` では `root` からの相対パス)。
    """

    external_id: str
    title: str
    content: str | None
    summary: str | None = None
    source_updated_at: datetime | None = None
    url: str | None = None
    path: str | None = None
    truncated: bool = False

    def document_id_in(self, source_id: str) -> str:
        return compute_document_id(source_id, self.external_id)

    def as_source(self, source_id: str, written_at: datetime) -> dict[str, Any]:
        """`_source`。`dynamic: strict` なので、`search-index.json` にある項目だけを書く。"""
        body_bytes = (self.content or "").encode()
        source: dict[str, Any] = {
            "document_id": self.document_id_in(source_id),
            "source_id": source_id,
            "external_id": unicodedata.normalize("NFC", self.external_id),
            "title": self.title,
            "mime_type": "text/plain",
            "size": len(body_bytes),
            "content_hash": hashlib.sha256(f"{self.title}\0".encode() + body_bytes).hexdigest(),
            "indexed_at": format_instant(written_at),
            "last_seen_at": format_instant(written_at),
            "truncated": self.truncated,
        }
        if self.source_updated_at is not None:
            source["source_updated_at"] = format_instant(self.source_updated_at)
        if self.url is not None:
            source["url"] = self.url
        if self.path is not None:
            source["path"] = self.path
        if self.content is None:
            source["index_status"] = "extract_failed"
            source["summary_status"] = "disabled"
            return source
        source["index_status"] = "indexed"
        source["content"] = self.content
        source["text_hash"] = hashlib.sha256(body_bytes).hexdigest()
        if self.summary is not None:
            source["summary"] = self.summary
            source["summary_status"] = "generated"
        else:
            source["summary_status"] = "disabled"
        return source


@dataclass(frozen=True)
class SearchProbeDocument:
    """障害系が Search の 3 エンドポイントを確かめるための、合成文書 1 件(専用の `source_id`)。"""

    source_id: str
    document_id: str
    content: str
    title: str


class SyntheticDocumentWriter:
    """検索インデックスのエイリアスへ、合成文書を Bulk で書き、自分の `source_id` だけを消す。

    構築時に `verify_loreley_it_opensearch` で接続先を確認し、確認できなければ例外にする
    (書き込みの口を作らない)。書き込み・削除の対象は `new_source_id` が作った `source_id` だけで、
    持っていない `source_id` や `it-search-` で始まらない値は拒否する。任意のクエリ・任意の
    インデックスを送る口は持たない。
    """

    def __init__(self, opensearch_url: str, *, alias: str = SEARCH_INDEX) -> None:
        self.backing_index = verify_loreley_it_opensearch(opensearch_url)
        self._alias = alias
        self._http = httpx.Client(base_url=opensearch_url, timeout=SYNTHETIC_HTTP_TIMEOUT_SECONDS)
        self._owned_source_ids: set[str] = set()

    def new_source_id(self, label: str) -> str:
        """`it-search-<label>-<一意な値>`。この実行で作った `source_id` として覚える。"""
        source_id = unique_id(f"search-{label}")
        assert source_id.startswith(SYNTHETIC_SOURCE_ID_PREFIX), source_id
        self._owned_source_ids.add(source_id)
        return source_id

    @contextmanager
    def owned_source(self, label: str) -> Iterator[str]:
        """`source_id` を作り、抜けるとき(テストの失敗を含む)に文書を消して 0 件を確認する。"""
        source_id = self.new_source_id(label)
        try:
            yield source_id
        finally:
            self.delete_source(source_id)

    def write(self, source_id: str, documents: Sequence[SyntheticDocument]) -> list[str]:
        """合成文書を Bulk で書き、refresh する。書いた `document_id` を並び順のまま返す。"""
        self._require_owned(source_id)
        written_at = datetime.now(UTC)
        document_ids: list[str] = []
        lines: list[str] = []
        pending_documents = 0
        pending_bytes = 0
        for document in documents:
            source = document.as_source(source_id, written_at)
            document_ids.append(source["document_id"])
            # `create` は、同じ ID の既存の文書を上書きしない。`_index` は書かず、パスの
            # エイリアスに任せる(他の索引に書けない)。
            action_line = json.dumps({"create": {"_id": source["document_id"]}})
            source_line = json.dumps(source, ensure_ascii=False)
            line_bytes = len(source_line.encode()) + len(action_line) + 2
            if pending_documents > 0 and (
                pending_documents >= BULK_CHUNK_SIZE
                or pending_bytes + line_bytes > BULK_CHUNK_MAX_BYTES
            ):
                self._post_bulk("\n".join(lines) + "\n")
                lines, pending_documents, pending_bytes = [], 0, 0
            lines += [action_line, source_line]
            pending_documents += 1
            pending_bytes += line_bytes
        if pending_documents > 0:
            self._post_bulk("\n".join(lines) + "\n")
        self._refresh()
        return document_ids

    def delete_source(self, source_id: str) -> None:
        """`source_id` との完全一致(`term`)の文書だけを消し、残りが 0 件であることを確認する。"""
        self._require_owned(source_id)
        response = self._post_retrying_429(
            f"/{self._alias}/_delete_by_query",
            params={"refresh": "true", "conflicts": "proceed", "wait_for_completion": "true"},
            json={"query": {"term": {"source_id": source_id}}},
        )
        assert response.status_code == 200, (
            f"delete_by_query of {source_id} failed: {response.status_code} {response.text[:300]}"
        )
        result = response.json()
        assert not result.get("failures"), f"delete_by_query had failures: {result['failures']}"
        remaining = self.count(source_id)
        assert remaining == 0, f"{remaining} synthetic documents of {source_id} remain after delete"

    def count(self, source_id: str) -> int:
        self._require_owned(source_id)
        self._refresh()
        response = self._post_retrying_429(
            f"/{self._alias}/_count", json={"query": {"term": {"source_id": source_id}}}
        )
        assert response.status_code == 200, f"count failed: {response.text[:300]}"
        return int(response.json()["count"])

    def cleanup_all(self) -> None:
        """セッションの最後の確認。作った `source_id` をもう一度消し、0 件を確認して閉じる。

        1 件の失敗で残りの `source_id` の削除を諦めない(合成文書を残さないため)。全件を試してから、
        失敗をまとめて送出する。
        """
        failures: list[Exception] = []
        try:
            for source_id in sorted(self._owned_source_ids):
                try:
                    self.delete_source(source_id)
                except Exception as error:
                    failures.append(error)
        finally:
            self._http.close()
        if failures:
            raise ExceptionGroup(
                f"{len(failures)} synthetic source_ids could not be cleaned up", failures
            )

    def _require_owned(self, source_id: str) -> None:
        if not source_id.startswith(SYNTHETIC_SOURCE_ID_PREFIX):
            raise SyntheticWriteRefusedError(
                f"{source_id!r} は {SYNTHETIC_SOURCE_ID_PREFIX} で始まりません"
            )
        if source_id not in self._owned_source_ids:
            raise SyntheticWriteRefusedError(
                f"{source_id!r} は、この実行で作った source_id ではありません"
            )

    def _refresh(self) -> None:
        response = self._post_retrying_429(f"/{self._alias}/_refresh")
        assert response.status_code == 200, f"refresh failed: {response.text[:300]}"

    def _post_retrying_429(self, path: str, **request: Any) -> httpx.Response:
        """429(5 MiB 級の文書を読んだ直後でヒープが埋まっている間のブレーカ)は待って送り直す。

        書き込み・削除・件数の確認は、数秒で回復する 429 で失敗させない(後始末の失敗を避ける)。
        """
        response = self._http.post(path, **request)
        for _ in range(WRITER_429_RETRIES):
            if response.status_code != 429:
                break
            time.sleep(WRITER_429_PAUSE_SECONDS)
            response = self._http.post(path, **request)
        return response

    def _post_bulk(self, ndjson: str) -> None:
        response = self._post_retrying_429(
            f"/{self._alias}/_bulk",
            content=ndjson.encode(),
            headers={"Content-Type": "application/x-ndjson"},
        )
        assert response.status_code == 200, (
            f"bulk failed: {response.status_code} {response.text[:300]}"
        )
        body = response.json()
        if body["errors"]:
            failed = [item for item in body["items"] if item["create"].get("error")]
            raise AssertionError(f"bulk had {len(failed)} errors: {failed[:3]}")


# --- 検索対象のディレクトリ ---


@dataclass(frozen=True)
class SourceDirectory:
    """データソース 1 つ分の検索対象ディレクトリ(ホストの `data/<source_id>/`)。

    Crawler には `DOCUMENTS_DIR` が `/data/documents` に `:ro` で mount されているので、ホスト側に
    置いたファイルが、コンテナ内の `container_root` から見える。Crawler は uid 10001 で動き、
    ホストの所有者と異なるため、ファイルは 0644、ディレクトリは 0755(others が読める)にする。
    """

    source_id: str

    @property
    def host_path(self) -> Path:
        return DOCUMENTS_DIR / self.source_id

    @property
    def container_root(self) -> str:
        """データソース設定の `connector_config.root` に書く、コンテナ内のパス。"""
        return f"{CONTAINER_DOCUMENTS_ROOT}/{self.source_id}"

    def create(self) -> None:
        self._make_directory(self.host_path)

    def write(self, relative_path: str, content: bytes) -> None:
        """ファイルを置く(あれば上書き)。親ディレクトリは 0755 で作る。"""
        path = self.host_path / relative_path
        self._make_directory(path.parent)
        path.write_bytes(content)
        path.chmod(0o644)

    def remove(self, relative_path: str) -> None:
        (self.host_path / relative_path).unlink()

    def cleanup(self) -> None:
        shutil.rmtree(self.host_path, ignore_errors=True)

    def document_id_of(self, relative_path: str) -> str:
        return compute_document_id(self.source_id, relative_path)

    @staticmethod
    def _make_directory(path: Path) -> None:
        # umask に依らず 0755 にするため、作った後に chmod する(`mkdir(mode=)` は umask の
        # 影響を受ける)。`data/` 自体と、その下の中間ディレクトリのどれもが、others に読めて入れる
        # 必要がある。
        missing = [directory for directory in [path, *path.parents] if not directory.exists()]
        path.mkdir(parents=True, exist_ok=True)
        for directory in missing:
            directory.chmod(0o755)


# --- データソース設定 ---

# 既定の設定。ttl は短く(10 分)、割合ルールは削除を妨げない値にする(AIT-21 など、削除を確認する
# テストは、必要な項目だけ上書きする)。
DEFAULT_TTL_SECONDS = 600
DEFAULT_RATIO_THRESHOLD_PERCENT = 50
DEFAULT_MIN_DELETE_COUNT = 0


def source_settings(directory: SourceDirectory, **overrides: Any) -> dict[str, Any]:
    """EP-03 `POST /sources` の本文。`root` はコンテナ内のパス。"""
    body: dict[str, Any] = {
        "source_id": directory.source_id,
        "connector_type": "file_system",
        "connector_config": {"root": directory.container_root},
        "ttl_seconds": DEFAULT_TTL_SECONDS,
        "ratio_threshold_percent": DEFAULT_RATIO_THRESHOLD_PERCENT,
        "min_delete_count": DEFAULT_MIN_DELETE_COUNT,
    }
    body.update(overrides)
    return body


def register_source(api: AdminApi, directory: SourceDirectory, **overrides: Any) -> dict[str, Any]:
    """データソースを EP-03 で登録し、201 を確認する。応答本文(保存された設定)を返す。"""
    return dict(expect_json(api.register_source(source_settings(directory, **overrides)), 201))


def run_crawl(
    api: AdminApi,
    opensearch: OpenSearchProbe,
    source_id: str,
    body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """EP-06 でクロールを起動し、`succeeded` で終わり、ロックが解放されるまで待つ。

    EP-10 のジョブ詳細を返す。`succeeded` 以外で終わったときは、原因が分かるよう理由つきで失敗させる
    (クロールの失敗を確かめるテストは、これを使わず自分で待つ)。
    """
    accepted = expect_json(api.start_crawl(source_id, body), 202)
    job = wait_for_job_terminal(api, accepted["job_id"])
    assert job["status"] == "succeeded", (
        f"the crawl of {source_id} must succeed: status={job['status']} "
        f"failure_reason={job['failure_reason']} failure_detail={job['failure_detail']}"
    )
    wait_for_lock_released(opensearch, source_id)
    return job


# --- 障害系: コンポーネントの停止と起動 ---

COMPOSE_PROJECT_NAME = "loreley-it"
COMPOSE_FILES = (
    REPOSITORY_ROOT / "deploy/compose/compose.yaml",
    REPOSITORY_ROOT / "tests/integration/api/compose.test.yaml",
)
# 障害系が止めてよいサービス。api は、認証のテストが再起動と停止中の View の確認のためだけに止める。
# opensearch-init は使い捨て。`web` は fixture ではなく実物で、api が `web` の `/healthz` を確認して
# EP-13 の `web` を判定する。
CONTROLLABLE_SERVICES = frozenset({"api", "crawler", "indexer", "opensearch", "web"})
# サービスを起動し直した後に、healthy になるのを待つサービス。OpenSearch の停止は、これに依存する
# Crawler・Indexer と、読み取りに使う api の見え方にも影響するので、4 つが揃うまで待つ。
SERVICES_TO_AWAIT_AFTER_START = {
    "api": ("api",),
    "crawler": ("crawler",),
    "indexer": ("indexer",),
    "opensearch": ("opensearch", "indexer", "crawler", "api"),
    "web": ("web",),
}
CONTROLLABLE_ACTIONS = frozenset({"stop", "start"})
# 障害系を許可する環境変数。スクリプトが export する(手動で pytest を直接実行したときに、意図せず
# コンテナを止めないため)。
ALLOW_COMPOSE_CONTROL_ENV = "LORELEY_IT_ALLOW_COMPOSE_CONTROL"
COMPOSE_COMMAND_TIMEOUT_SECONDS = 120.0
DOCKER_INSPECT_TIMEOUT_SECONDS = 30.0


def is_compose_control_allowed() -> bool:
    return os.environ.get(ALLOW_COMPOSE_CONTROL_ENV) == "1"


def compose_environment() -> dict[str, str]:
    """`docker compose` を実行する環境変数。

    compose は全サービスを解釈するので、検索対象の mount 元の変数が空だと既定値で解釈される。
    値は stop・start・ps・logs の結果に影響しないが、スクリプトと同じ値にそろえる。
    """
    return {**os.environ, "CRAWLER_DOCUMENTS_DIR": str(DOCUMENTS_DIR)}


def _compose_base_command() -> list[str]:
    """プロジェクト名と compose ファイルを固定した `docker compose` の前半(常にこの 2 つだけ)。"""
    command = ["docker", "compose", "-p", COMPOSE_PROJECT_NAME]
    for compose_file in COMPOSE_FILES:
        command += ["-f", str(compose_file)]
    return command


def build_compose_command(action: str, service: str) -> list[str]:
    """`docker compose stop|start <service>` の引数リスト。プロジェクトと許可リストを固定する。

    shell を介さず引数リストで実行する。許可リストにない操作・サービスは、組み立て前に拒否する。
    """
    if action not in CONTROLLABLE_ACTIONS:
        raise ValueError(
            f"compose action {action!r} is not allowed: {sorted(CONTROLLABLE_ACTIONS)}"
        )
    require_controllable_service(service)
    return [*_compose_base_command(), action, service]


def require_controllable_service(service: str) -> None:
    if service not in CONTROLLABLE_SERVICES:
        raise ValueError(
            f"compose service {service!r} is not allowed: {sorted(CONTROLLABLE_SERVICES)}"
        )


class ComposeControl:
    """障害系のテストが、`loreley-it` のサービスを止めて起動し、healthy まで待つ。

    操作できるのはプロジェクト `loreley-it` の `api`・`crawler`・`indexer`・`opensearch`・`web` の
    `stop`・`start` だけ(`build_compose_command`)。開発用スタックや他のプロジェクトのコンテナには
    触れない。
    テストは、止める区間を `stopped`(with 文)で囲む。区間を抜けるとき(テストの失敗を含む)に、
    必ず `start` して、healthy に戻るのを上限つきで確認する。
    ほかに行うのは、`api` の作り直し(`recreated_api`)と `opensearch-init` の再実行だけ。
    """

    @contextmanager
    def recreated_api(self, env: dict[str, str]) -> Iterator[None]:
        """compose の変数を `env` にして `api` を作り直した状態の区間。抜けるときに元へ戻す。"""
        try:
            self._recreate_api(env)
            yield
        finally:
            self._recreate_api({})

    def run_opensearch_init(self) -> None:
        """索引の初期化をもう一度実行する(版を上げて `up -d` したときと同じ)。"""
        self._run_compose(["run", "--rm", "--no-deps", "-T", "opensearch-init"], {})

    def _recreate_api(self, env: dict[str, str]) -> None:
        self._run_compose(["up", "-d", "--no-deps", "--force-recreate", "api"], env)
        self.wait_all_healthy(("api",))

    def _run_compose(self, arguments: list[str], env: dict[str, str]) -> None:
        result = subprocess.run(
            [*_compose_base_command(), *arguments],
            cwd=REPOSITORY_ROOT,
            env=self._environment() | env,
            capture_output=True,
            text=True,
            timeout=COMPOSE_COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        assert result.returncode == 0, (
            f"docker compose {' '.join(arguments)} failed ({result.returncode}): "
            f"{result.stderr[-500:]}"
        )

    @contextmanager
    def stopped(self, service: str) -> Iterator[None]:
        """`service` を止めた状態にする区間。抜けるときに、必ず起動し直して healthy まで待つ。

        停止の途中で失敗したとき(コンテナだけが止まっていて、コマンドがタイムアウトした場合など)も
        復旧する。起動済みのサービスに `start` を呼んでも害はない。復旧に失敗したときは、後続の
        テストが壊れた状態で走らないよう、例外にする(上限は `SERVICE_RECOVERY_TIMEOUT_SECONDS`)。
        """
        require_controllable_service(service)
        try:
            self.stop(service)
            yield
        finally:
            self.start(service)
            self.wait_all_healthy(SERVICES_TO_AWAIT_AFTER_START[service])

    def stop(self, service: str) -> None:
        self._run(build_compose_command("stop", service), service)

    def start(self, service: str) -> None:
        self._run(build_compose_command("start", service), service)

    def wait_healthy(
        self, service: str, *, timeout_secs: float = SERVICE_RECOVERY_TIMEOUT_SECONDS
    ) -> None:
        """コンテナが running かつ healthcheck が healthy になるのを待つ(上限つき)。"""
        poll_until(
            lambda: self._container_state(service),
            lambda state: state == "running healthy",
            timeout_secs=timeout_secs,
            poll_interval_secs=SERVICE_RECOVERY_POLL_INTERVAL_SECONDS,
            what=f"{service} becoming healthy",
        )

    def wait_all_healthy(
        self, services: Iterable[str], *, timeout_secs: float = SERVICE_RECOVERY_TIMEOUT_SECONDS
    ) -> None:
        """すべてのサービスが healthy になるのを待つ。上限(`timeout_secs`)は全体で 1 つ。"""
        deadline = time.monotonic() + timeout_secs
        for service in services:
            self.wait_healthy(service, timeout_secs=max(deadline - time.monotonic(), 0.0))

    def _run(self, command: list[str], service: str) -> None:
        # 操作の前に、プロジェクトにコンテナが実在することを確認する(別の名前を指す事故を避ける)。
        self._container_id(service)
        result = subprocess.run(
            command,
            cwd=REPOSITORY_ROOT,
            env=self._environment(),
            capture_output=True,
            text=True,
            timeout=COMPOSE_COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        assert result.returncode == 0, (
            f"{' '.join(command[-2:])} failed ({result.returncode}): {result.stderr[-500:]}"
        )

    def _container_id(self, service: str) -> str:
        result = subprocess.run(
            [*_compose_base_command(), "ps", "-aq", service],
            cwd=REPOSITORY_ROOT,
            env=self._environment(),
            capture_output=True,
            text=True,
            timeout=DOCKER_INSPECT_TIMEOUT_SECONDS,
            check=False,
        )
        container_id = result.stdout.strip()
        assert result.returncode == 0 and container_id, (
            f"{service} has no container in project {COMPOSE_PROJECT_NAME}: "
            f"rc={result.returncode} {result.stderr[-300:]}"
        )
        return container_id

    def _container_state(self, service: str) -> str:
        """`<running|exited|...> <healthy|unhealthy|starting|none>`(healthcheck なしは none)。"""
        template = (
            "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}"
        )
        result = subprocess.run(
            ["docker", "inspect", "-f", template, self._container_id(service)],
            capture_output=True,
            text=True,
            timeout=DOCKER_INSPECT_TIMEOUT_SECONDS,
            check=False,
        )
        return result.stdout.strip() or f"inspect failed: {result.stderr.strip()}"

    @staticmethod
    def _environment() -> dict[str, str]:
        return compose_environment()


# --- 5 MiB 級の機能テスト・実測(環境変数で有効にしたときだけ動く) ---
# 既定では skip する(スクリプトと CI はこの 2 つを渡さない。5 MiB 級の文書は Docker のメモリ
# (約 4 GB)を使い、実測は時間がかかるため)。ローカルの P6 では必ず有効にして実行する。有効にした
# のに安全条件・スタックの状態・容量などで実行できないときは、skip ではなく失敗にする。

SEARCH_HEAVY_ENV = "LORELEY_IT_SEARCH_HEAVY"
SEARCH_MEASURE_ENV = "LORELEY_IT_SEARCH_MEASURE"
SKIP_REASON_HEAVY = f"{SEARCH_HEAVY_ENV}=1 でないため、5 MiB 級の機能テストは行わない"
SKIP_REASON_MEASURE = f"{SEARCH_MEASURE_ENV}=1 でないため、Search の実測は行わない"


def is_search_heavy_enabled() -> bool:
    return os.environ.get(SEARCH_HEAVY_ENV) == "1"


def is_search_measure_enabled() -> bool:
    return os.environ.get(SEARCH_MEASURE_ENV) == "1"


def is_heavy_or_measure_enabled() -> bool:
    return is_search_heavy_enabled() or is_search_measure_enabled()


# --- 長文の合成(5 MiB 級) ---

HEAVY_TEXT_UTF8_BYTES = 5 * 1024 * 1024
LONG_TEXT_KINDS = ("ja_prose", "ascii_prose", "ja_unbroken")
POSITIONS = ("start", "middle", "end")
# 種類ごとの、先頭・中央・末尾に 1 回ずつ置く当たりの語(種類をまたいで当たらないよう別の語にする)。
# 句読点のない連続(`ja_unbroken`)の当たりは、本文と同じ文字種(漢字)にする: 別の文字種
# (英字など)を挟むと、そこが区切りになって断片が短くなり、最悪の形(本文全体が 1 断片)を作れない。
# 2 字以上にする: 1 文字は 2-gram にならず、連続の中で kuromoji の語に切り出される保証もない。
# どの字も本文の漢字の範囲(`_KANJI_POOL`)の外にある。
LONG_TEXT_MARKERS = {
    "ja_prose": {"start": "zqjastartmark", "middle": "zqjamiddlemark", "end": "zqjaendmark"},
    "ascii_prose": {"start": "zqasstartmark", "middle": "zqasmiddlemark", "end": "zqasendmark"},
    "ja_unbroken": {"start": "\u9fa0\u9fa1", "middle": "\u9f9c\u9f9d", "end": "\u9f98\u9f99"},
}
_KANJI_POOL = [chr(0x4E00 + n) for n in range(1500)]
# 日本語の文章は漢字約 5 割・ひらがな約 5 割(すべて UTF-8 で 3 バイト)。ひらがなから U+3095・U+3096
# (ゕ・ゖ)を除く: 実機の unified ハイライタ(Java の BreakIterator)がこの 2 文字を区切りとして扱い、
# 断片がそこで切れるため。
_JAPANESE_POOL = [*_KANJI_POOL, *[chr(code) for code in range(0x3041, 0x3095)] * 20]
_JAPANESE_BYTES_PER_CHAR = 3
_VOCABULARY_SIZE = 5000


@dataclass(frozen=True)
class LongText:
    """5 MiB 級の合成本文。`markers` の語が、先頭・中央・末尾に 1 回ずつ現れる。"""

    kind: str
    content: str
    utf8_bytes: int
    markers: dict[str, str]

    def position_of(self, position: str) -> int:
        """`position`(start・middle・end)の当たりの、本文中のコードポイントの位置。"""
        return self.content.index(self.markers[position])


def make_long_text(
    kind: str, utf8_bytes: int = HEAVY_TEXT_UTF8_BYTES, *, seed: int = 20261207
) -> LongText:
    """`kind` の合成本文を、UTF-8 で約 `utf8_bytes`(多くて数百バイト超)になるまで作る。

    - `ja_prose`: 句点で終わる漢字かな混じりの文の並び(通常の文書に近い)
    - `ascii_prose`: 空白で区切った英小文字の語の並び(ピリオドで終わる文)
    - `ja_unbroken`: 漢字だけの連続(句読点・空白・他の文字種がない。`digest` が本文全体に及びうる
      最悪の形。かな・英字が混じると、文字種の変わり目が区切りになって断片が短くなる)
    同じ `kind`・`utf8_bytes`・`seed` なら同じ本文になる。
    """
    markers = LONG_TEXT_MARKERS[kind]
    rng = random.Random(f"{seed}-{kind}-{utf8_bytes}")
    if kind == "ja_prose":
        content = _japanese_prose(rng, utf8_bytes, markers)
    elif kind == "ascii_prose":
        content = _ascii_prose(rng, utf8_bytes, markers)
    else:
        content = _japanese_unbroken(rng, utf8_bytes, markers)
    return LongText(
        kind=kind, content=content, utf8_bytes=len(content.encode()), markers=dict(markers)
    )


def _japanese_prose(rng: random.Random, utf8_bytes: int, markers: dict[str, str]) -> str:
    sentences: list[str] = []
    total_bytes = 0
    while total_bytes < utf8_bytes:
        length = rng.randint(20, 60)
        sentences.append("".join(rng.choices(_JAPANESE_POOL, k=length)) + "。")
        total_bytes += (length + 1) * _JAPANESE_BYTES_PER_CHAR
    last = len(sentences) - 1
    for index, position in ((0, "start"), (last // 2, "middle"), (last, "end")):
        sentences[index] = f"{markers[position]}を含む一文。"
    return "".join(sentences)


def _ascii_prose(rng: random.Random, utf8_bytes: int, markers: dict[str, str]) -> str:
    letters = "abcdefghijklmnopqrstuvwxyz"
    vocabulary = [
        "".join(rng.choices(letters, k=rng.randint(3, 9))) for _ in range(_VOCABULARY_SIZE)
    ]
    sentences: list[str] = []
    total_bytes = 0
    while total_bytes < utf8_bytes:
        sentence = " ".join(rng.choices(vocabulary, k=rng.randint(8, 15))) + ". "
        sentences.append(sentence)
        total_bytes += len(sentence)
    last = len(sentences) - 1
    for index, position in ((0, "start"), (last // 2, "middle"), (last, "end")):
        sentences[index] = f"{markers[position]} appears here. "
    return "".join(sentences)


def _japanese_unbroken(rng: random.Random, utf8_bytes: int, markers: dict[str, str]) -> str:
    num_chars = utf8_bytes // _JAPANESE_BYTES_PER_CHAR - len(markers)
    body = "".join(rng.choices(_KANJI_POOL, k=num_chars))
    half = num_chars // 2
    return markers["start"] + body[:half] + markers["middle"] + body[half:] + markers["end"]


# --- 429 由来の 503 の裏付け(0004 S1) ---
# api は OpenSearch の 429 を、再試行(最大 2 回。呼び出しは最大 3 回)しても続いたときだけ
# 503 `unavailable` にする。再試行の途中の 429 は、アプリのログに出ない(`opensearch` ロガーは
# ERROR 以上に固定)。最終失敗は WARNING の `opensearch read failed: ... status=429` が 1 行出る。
# 裏付けは次の 2 つ。
#   (a) api のログの `status=429` の行数(最終失敗の件数)。`status=429` 以外の失敗の行(下の
#       `OTHER_UNAVAILABLE_LOG_MARKERS` を含む)が増えていれば、429 以外の原因の 503 が混じっている
#   (b) OpenSearch が数える拒否の累計(`search` の `rejected`、サーキットブレーカの `tripped`。
#       再試行を含む 429 の総数の目安)。(b) と (a) の差が、再試行で吸収された 429 の目安

READ_FAILED_LOG_MARKER = "opensearch read failed"
# 503 `unavailable` になりうる、`opensearch read failed` 以外の経路のログの文言(`other` に数える)。
# アプリのコードは import せず、文言を文字列で持つ。アプリ側の文言を変えたら、ここも直す
# (直し忘れると、その経路の 503 が「裏付けのない 503」として検出されなくなる)。
# 出典(apps/api/src/loreley_api/ 以下):
#   - infrastructure/opensearch/failure.py `failed_from_exception`: 400(`RequestError`)は ERROR
#     `opensearch rejected a request: ... status=400`(応答は他の失敗と同じ 503)
#   - infrastructure/opensearch/responses.py: `mget` の一部の文書の失敗は WARNING
#     `opensearch mget had failed documents: ...`(その文書は `unavailable` の失敗になる)
#   - search/services/unreadable_log.py: ERROR `search document has unreadable fields: ...`
#     (SEP-01 は行を除外、SEP-02 は形の異常として拒否)
#   - search/services/source_list.py: ERROR `search source has unreadable fields: ...`
#     (SEP-03 の行の除外)
# 除外(`outcome=excluded`)は 503 にならないが、同じ窓にあれば安全側に疑う(原因不明として数える)。
OTHER_UNAVAILABLE_LOG_MARKERS = (
    "opensearch rejected a request",
    "opensearch mget had failed documents",
    "search document has unreadable fields",
    "search source has unreadable fields",
)
READ_FAILED_STATUS_PATTERN = re.compile(r"\bstatus=(\d+|n/a)\b")
READ_FAILED_TIMEOUT_MARKER = "kind=timeout"
# 最終失敗のログが、docker のログに現れるまでの待ち。
LOG_APPEARANCE_TIMEOUT_SECONDS = 10.0
LOG_APPEARANCE_POLL_INTERVAL_SECONDS = 0.5
LOG_WINDOW_MARGIN_SECONDS = 600
_PROCESS_STARTED_AT = time.monotonic()


@dataclass(frozen=True)
class ReadFailureCounts:
    """api のログの、503 `unavailable` になりうる最終失敗の行数。

    `status_429` は `opensearch read failed ... status=429`。`timeout` は同じ行の `kind=timeout`
    (読み取りのタイムアウト。ステータスなし)。Search は、タイムアウトも 429 も同じ 503
    `unavailable` で返すので、応答だけでは区別できず、ログで分ける。`other` は、それ以外の
    `opensearch read failed`(`status=429` でも `kind=timeout` でもない)と、
    `OTHER_UNAVAILABLE_LOG_MARKERS` の行(400 の拒否・`mget` の失敗・読めない値のある文書)。
    """

    status_429: int
    timeout: int
    other: int


def count_read_failures(lines: Iterable[str]) -> ReadFailureCounts:
    """api のログの行から、503 `unavailable` になりうる最終失敗を、原因ごとに数える。"""
    status_429 = 0
    timeout = 0
    other = 0
    for line in lines:
        if READ_FAILED_LOG_MARKER not in line:
            if any(marker in line for marker in OTHER_UNAVAILABLE_LOG_MARKERS):
                other += 1
            continue
        match = READ_FAILED_STATUS_PATTERN.search(line)
        if match is not None and match.group(1) == "429":
            status_429 += 1
        elif READ_FAILED_TIMEOUT_MARKER in line:
            timeout += 1
        else:
            other += 1
    return ReadFailureCounts(status_429=status_429, timeout=timeout, other=other)


class ApiLogReader:
    """api コンテナのログを `docker compose logs` で読む(読み取りだけ。プロジェクトを固定)。

    ログの長さが増えても、時刻の比較は使わない(ホストと Docker の時計のずれに左右されないよう、
    スナップショットの差で数える)。`--since` はこのプロセスの開始より前に遡る相対時間。
    """

    def lines(self) -> list[str]:
        since_seconds = int(time.monotonic() - _PROCESS_STARTED_AT) + LOG_WINDOW_MARGIN_SECONDS
        command = [
            *_compose_base_command(),
            "logs",
            "--no-color",
            "--no-log-prefix",
            "--since",
            f"{since_seconds}s",
            "api",
        ]
        result = subprocess.run(
            command,
            cwd=REPOSITORY_ROOT,
            env=compose_environment(),
            capture_output=True,
            text=True,
            timeout=COMPOSE_COMMAND_TIMEOUT_SECONDS,
            check=False,
        )
        assert result.returncode == 0, (
            f"docker compose logs api failed ({result.returncode}): {result.stderr[-300:]}"
        )
        return result.stdout.splitlines()

    def read_failure_counts(self) -> ReadFailureCounts:
        return count_read_failures(self.lines())

    def count_lines_containing(self, text: str) -> int:
        return sum(1 for line in self.lines() if text in line)


@dataclass(frozen=True)
class RejectionSnapshot:
    """ある時点の、api のログの最終失敗と OpenSearch の拒否・接続の累計。差を取って使う。"""

    final_failures_429: int
    final_failures_timeout: int
    final_failures_other: int
    search_rejected: int
    breaker_tripped: int
    http_total_opened: int

    def __sub__(self, earlier: "RejectionSnapshot") -> "RejectionSnapshot":
        return RejectionSnapshot(
            final_failures_429=self.final_failures_429 - earlier.final_failures_429,
            final_failures_timeout=self.final_failures_timeout - earlier.final_failures_timeout,
            final_failures_other=self.final_failures_other - earlier.final_failures_other,
            search_rejected=self.search_rejected - earlier.search_rejected,
            breaker_tripped=self.breaker_tripped - earlier.breaker_tripped,
            http_total_opened=self.http_total_opened - earlier.http_total_opened,
        )

    @property
    def server_side_429(self) -> int:
        """OpenSearch が数えた拒否の合計(再試行を含む 429 の総数の目安)。"""
        return self.search_rejected + self.breaker_tripped


class RejectionObserver:
    def __init__(self, probe: OpenSearchProbe, logs: ApiLogReader) -> None:
        self._probe = probe
        self._logs = logs

    def snapshot(self) -> RejectionSnapshot:
        failures = self._logs.read_failure_counts()
        counters = self._probe.rejection_counters()
        return RejectionSnapshot(
            final_failures_429=failures.status_429,
            final_failures_timeout=failures.timeout,
            final_failures_other=failures.other,
            search_rejected=counters.search_rejected,
            breaker_tripped=counters.breaker_tripped,
            http_total_opened=counters.http_total_opened,
        )

    def wait_for_final_failures(
        self, baseline: RejectionSnapshot, expected: int, *, allow_timeouts: bool
    ) -> RejectionSnapshot:
        """`baseline` から `expected` 件以上の説明できる最終失敗がログに出るのを待つ。

        説明できる失敗は `status=429`(`allow_timeouts` のときは読み取りのタイムアウトも)。
        """

        def explained(snapshot: RejectionSnapshot) -> int:
            delta = snapshot - baseline
            timeouts = delta.final_failures_timeout if allow_timeouts else 0
            return delta.final_failures_429 + timeouts

        causes = "status=429 or kind=timeout" if allow_timeouts else "status=429"
        return poll_until(
            lambda: self.snapshot(),
            lambda snapshot: explained(snapshot) >= expected,
            timeout_secs=LOG_APPEARANCE_TIMEOUT_SECONDS,
            poll_interval_secs=LOG_APPEARANCE_POLL_INTERVAL_SECONDS,
            what=f"{expected} final failures with {causes} in the api log (503 without evidence)",
        )


def is_unavailable_response(response: httpx.Response) -> bool:
    """503 `unavailable`・`retryable=true`(OpenSearch の失敗の応答の形。S 2.5)。"""
    if response.status_code != 503:
        return False
    try:
        error = response.json().get("error")
    except ValueError:
        return False
    return (
        isinstance(error, dict)
        and error.get("code") == "unavailable"
        and error.get("retryable") is True
    )


def assert_unavailable_is_429(
    unavailable_count: int,
    observer: RejectionObserver,
    baseline: RejectionSnapshot,
    what: str,
    *,
    allow_timeouts: bool = False,
) -> RejectionSnapshot:
    """503 `unavailable` が `unavailable_count` 件あったとき、すべて 429 由来だと裏付ける。

    裏付けが取れなければ(`status=429` の最終失敗の行が 503 の件数に満たない、または 429 以外の
    最終失敗の行がある)失敗にする。裏付けに使った `baseline` からの差を返す。

    `allow_timeouts` は実測用: 過負荷で読み取りがタイムアウトした 503(ログの `kind=timeout`)も、
    原因が分かる 503 として許容する(機能テストでは許容しない。実測では、過負荷の結果として起きうる
    ので、件数を別に記録する)。
    """
    if unavailable_count == 0:
        return observer.snapshot() - baseline
    after = observer.wait_for_final_failures(
        baseline, unavailable_count, allow_timeouts=allow_timeouts
    )
    delta = after - baseline
    timeouts = 0 if allow_timeouts else delta.final_failures_timeout
    unexplained = delta.final_failures_other + timeouts
    assert unexplained == 0, (
        f"{what}: {unexplained} read failures in the api log were not status=429 "
        f"(a 503 that is not caused by 429: {delta})"
    )
    return delta


class Unavailable429Tolerance:
    """機能テストが 503 を許容してよい条件(429 由来と裏付けられた 503 `unavailable` だけ)。

    `send` の応答が 503 `unavailable`・`retryable=true` のときだけ、ログで 429 由来と裏付けて
    から、少し待って送り直す(裏付けられない 503 と、それ以外の応答は、そのまま返して呼び出し側の
    検査で失敗させる)。送り直しても 503 が続くときは、検証できないので失敗にする。
    """

    MAX_ATTEMPTS = 6
    PAUSE_SECONDS = 5.0
    # 5 MiB 級の読み取りは、続けて送るとヒープが埋まって 429 になる(設計 B-4 の実測: 1 秒に 2 要求
    # なら 0 件)。機能テストは 429 を起こすことが目的ではないので、1 要求ごとに間を空ける。
    PACE_SECONDS = 0.5

    def __init__(self, observer: RejectionObserver) -> None:
        self._observer = observer
        self._baseline = observer.snapshot()
        self.tolerated_responses = 0

    def send(self, send: Callable[[], httpx.Response], what: str) -> httpx.Response:
        for _ in range(self.MAX_ATTEMPTS):
            response = send()
            if not is_unavailable_response(response):
                time.sleep(self.PACE_SECONDS)
                return response
            self.tolerated_responses += 1
            assert_unavailable_is_429(
                self.tolerated_responses, self._observer, self._baseline, what
            )
            time.sleep(self.PAUSE_SECONDS)
        raise AssertionError(
            f"{what}: still 503 after {self.MAX_ATTEMPTS} attempts (all caused by 429; "
            "the response cannot be verified)"
        )

    def summary(self) -> RejectionSnapshot:
        return self._observer.snapshot() - self._baseline


# --- コンテナの CPU・メモリのサンプリング ---

_MEMORY_PATTERN = re.compile(r"([\d.]+)\s*([KMG]i?B|B)")
_MEMORY_UNIT_MIB = {
    "B": 1 / (1024 * 1024),
    "KB": 1 / 1024,
    "KiB": 1 / 1024,
    "MB": 1.0,
    "MiB": 1.0,
    "GB": 1024.0,
    "GiB": 1024.0,
}
SAMPLED_SERVICES = ("api", "opensearch")
# `docker stats` が失敗したときの、次の試行までの待ち。
STATS_RETRY_PAUSE_SECONDS = 1.0


@dataclass(frozen=True)
class ContainerSample:
    elapsed_secs: float
    service: str
    cpu_percent: float
    memory_mib: float


def parse_memory_mib(usage: str) -> float:
    """`docker stats` の `MemUsage`(`71.01MiB / 3.843GiB`)の使用量の側を MiB にする。"""
    match = _MEMORY_PATTERN.match(usage.strip())
    assert match is not None, f"unexpected MemUsage: {usage!r}"
    return float(match.group(1)) * _MEMORY_UNIT_MIB[match.group(2)]


class ContainerStatsSampler:
    """`docker stats --no-stream` を繰り返し、api・opensearch の CPU とメモリを記録する。

    `docker stats --no-stream` 1 回が 1〜2 秒かかるので、間を空けずに繰り返す(実際の間隔は
    `median_interval_secs`)。`with` 文で囲んだ区間をサンプリングする。
    """

    def __init__(self, services: Sequence[str] = SAMPLED_SERVICES) -> None:
        self._container_ids = {
            service: compose_service_container_id(service) for service in services
        }
        self.samples: list[ContainerSample] = []
        # `docker stats` の失敗・解釈できない出力の回数。サンプルが 0 件のときの切り分けに使う。
        self.failed_attempts = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._started_at = 0.0

    def __enter__(self) -> "ContainerStatsSampler":
        self._started_at = time.monotonic()
        self._thread.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._stop.set()
        self._thread.join(timeout=DOCKER_INSPECT_TIMEOUT_SECONDS * 2)

    def summary(self, service: str) -> dict[str, float | int]:
        """`service` のサンプルの件数・CPU(最大・平均 %)・メモリ(最大・平均 MiB)。"""
        picked = [sample for sample in self.samples if sample.service == service]
        if not picked:
            return {"samples": 0, "failed_attempts": self.failed_attempts}
        cpus = [sample.cpu_percent for sample in picked]
        memories = [sample.memory_mib for sample in picked]
        return {
            "samples": len(picked),
            "cpu_max_percent": round(max(cpus), 1),
            "cpu_mean_percent": round(sum(cpus) / len(cpus), 1),
            "memory_max_mib": round(max(memories), 1),
            "memory_mean_mib": round(sum(memories) / len(memories), 1),
            "failed_attempts": self.failed_attempts,
        }

    def median_interval_secs(self) -> float | None:
        times = sorted({sample.elapsed_secs for sample in self.samples})
        gaps = [later - earlier for earlier, later in itertools.pairwise(times)]
        return round(statistics.median(gaps), 2) if gaps else None

    def _run(self) -> None:
        by_container = {
            container_id: service for service, container_id in self._container_ids.items()
        }
        while not self._stop.is_set():
            try:
                self._sample_once(by_container)
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, AssertionError):
                # 1 回の失敗で測定を止めない(ValueError は JSON の解釈、AssertionError は
                # `parse_memory_mib` の想定外の形)。
                self.failed_attempts += 1
                self._stop.wait(STATS_RETRY_PAUSE_SECONDS)

    def _sample_once(self, by_container: dict[str, str]) -> None:
        result = subprocess.run(
            ["docker", "stats", "--no-stream", "--format", "{{json .}}", *by_container],
            capture_output=True,
            text=True,
            timeout=DOCKER_INSPECT_TIMEOUT_SECONDS,
            check=False,
        )
        elapsed = time.monotonic() - self._started_at
        if result.returncode != 0:
            # 失敗が続いても、`docker` を休みなく呼び続けないよう、短く待つ。
            self.failed_attempts += 1
            self._stop.wait(STATS_RETRY_PAUSE_SECONDS)
            return
        for line in result.stdout.splitlines():
            row = json.loads(line)
            service = next(
                (name for cid, name in by_container.items() if cid.startswith(row["ID"])), None
            )
            if service is None:
                continue
            self.samples.append(
                ContainerSample(
                    elapsed_secs=elapsed,
                    service=service,
                    cpu_percent=float(row["CPUPerc"].rstrip("%")),
                    memory_mib=parse_memory_mib(row["MemUsage"]),
                )
            )


def compose_service_container_id(service: str) -> str:
    """`loreley-it` プロジェクトの `service` のコンテナ ID(読み取りだけ)。なければ失敗。"""
    result = subprocess.run(
        [*_compose_base_command(), "ps", "-q", service],
        cwd=REPOSITORY_ROOT,
        env=compose_environment(),
        capture_output=True,
        text=True,
        timeout=DOCKER_INSPECT_TIMEOUT_SECONDS,
        check=False,
    )
    container_id = result.stdout.strip()
    assert result.returncode == 0 and container_id, (
        f"{service} has no container in project {COMPOSE_PROJECT_NAME}: {result.stderr[-300:]}"
    )
    return container_id


def container_run_state(service: str) -> str:
    """`running 0 False`(状態・再起動の回数・OOM で止められたか)。負荷で落ちていないかの確認。"""
    result = subprocess.run(
        [
            "docker",
            "inspect",
            "-f",
            "{{.State.Status}} {{.RestartCount}} {{.State.OOMKilled}}",
            compose_service_container_id(service),
        ],
        capture_output=True,
        text=True,
        timeout=DOCKER_INSPECT_TIMEOUT_SECONDS,
        check=False,
    )
    return result.stdout.strip() or f"inspect failed: {result.stderr.strip()}"


def summarize_ms(values: Sequence[float]) -> dict[str, float | int]:
    """応答時間(ミリ秒)の件数・最小・中央値・95 パーセンタイル(最も近い順位)・最大。"""
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    p95_index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return {
        "n": len(ordered),
        "min_ms": round(ordered[0], 1),
        "p50_ms": round(statistics.median(ordered), 1),
        "p95_ms": round(ordered[p95_index], 1),
        "max_ms": round(ordered[-1], 1),
    }
