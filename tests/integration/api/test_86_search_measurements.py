"""SIT-110〜SIT-115: Search API の負荷の実測(合否なし。`[observed]` で値を記録する)。

環境変数 `LORELEY_IT_SEARCH_MEASURE=1` のときだけ動く(未設定なら skip。スクリプトと CI は渡さない)。
有効なのに安全条件・スタックの状態などで実行できないときは、skip ではなく失敗にする。

目的:
    将来のチューニングのための基礎データを残す(0003 R2・0004 S2)。本格的な負荷試験基盤ではない。
    **値(所要時間・件数・CPU・メモリ)に対する assertion は置かない**。確認するのは、Search・Admin・
    `/healthz` の応答が、200 か、429 由来と裏付けられた 503 `unavailable`(`retryable=true`)の
    どちらかであることだけ(0004 S1。api のログの `opensearch read failed ... status=429` の行数で
    裏付ける。応答の正しさそのものは `test_85_search_long_text.py` が確認する)。
      - SIT-110: Search 負荷なしの基準値(Admin の EP-01・`/healthz`・Search)
      - SIT-111: Search 同時実行 4・8・16 の Search の応答時間・429 と、その最中の Admin・`/healthz`
      - SIT-112: Search 同時実行 16 + Admin 同時実行(4・8・16)。Admin の応答時間・失敗と、
        OpenSearch への接続の作り直しの観測
      - SIT-113: 5 MiB 級の文書の並列取得・検索(ハイライトあり)での api の CPU・メモリと `/healthz`
      - SIT-114: 0004 S2 の最悪ケース(5 MiB 級・キーワードなし・ハイライトあり・`limit=100`)。
        単独と、Search 同時実行 4・8・16、その最中の Admin・`/healthz`、api の CPU・メモリ
      - SIT-115: 区切りのない漢字だけの 5 MiB 級の本文(OpenSearch の断片が本文全体になる最悪の形。API が
        `digest` を 300 コードポイントに切る)の同じ測定。`digest` の長さと応答の大きさの記録を含む

測り方(条件はすべて `[observed]` に出す):
    - 負荷は、同じ api(`127.0.0.1:8080`)へ、ホストの Python のスレッドから、**一定時間(`PHASE`)
      背中合わせに**要求を送る(1 ワーカーは応答を受け取ったらすぐ次を送る)。Admin・`/healthz` の
      応答時間は、同じ時間の間に別のスレッドが 0.2 秒おきに 1 回ずつ測る。応答時間はクライアントから
      見た値(ホスト側のスレッド・GIL の影響を含む)。
    - 429: 最終的な失敗(再試行を尽くして 503 になったもの)は、api のログの `status=429` の行数。
      再試行を含む 429 の総数は、OpenSearch が数える `thread_pool.search.rejected` と
      `breakers.*.tripped` の増加。差が、再試行で吸収された 429 の目安(アプリのログには出ない)。
    - 接続の作り直し: urllib3 の "Connection pool is full, discarding connection" は WARNING で、
      api の `urllib3` ロガーは ERROR 以上に固定されているため、ログには出ない(出ないことは
      起きていない証拠にならない)。代わりに `_nodes/stats/http` の `total_opened`(OpenSearch への
      接続の累計)の増加を、同じ長さの無負荷の時間の増加と並べて記録する。
    - 5 MiB 級の文書は、1 MiB・4 件から段階的に増やす(`LONG_STAGES`)。段階ごとに最悪ケースの
      単独実行を測り、不安定(200 以外・再起動・OOM)なら増やすのをやめ、直前の段階で残りを測る
      (1 段目が不安定なら、その段階を使う)。裏付けのない 503 などの S1 違反は、段階を止めずに失敗にする。

参照する設計書の章:
    - search-api-architecture-v0.2.md 10.1・10.2(429・同時実行の枠)、12(負荷)、13.6(長文)
    - search-api-v0.2.md 6.4(R-1・R-2)、SAPI-U-11・U-14

扱うシナリオ: SIT-110〜SIT-115(各テストの docstring)
"""

import random
import threading
import time
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest

from auth_support import AdminSignIn
from support import (
    ADMIN_API_URL,
    LONG_TEXT_MARKERS,
    SKIP_REASON_MEASURE,
    AdminApi,
    ApiLogReader,
    ContainerStatsSampler,
    OpenSearchProbe,
    RejectionObserver,
    SearchApi,
    SyntheticDocument,
    SyntheticDocumentWriter,
    assert_unavailable_is_429,
    container_run_state,
    is_search_measure_enabled,
    is_unavailable_response,
    make_long_text,
    observed,
    summarize_ms,
)

pytestmark = pytest.mark.skipif(not is_search_measure_enabled(), reason=SKIP_REASON_MEASURE)

# 1 つの条件を測る時間(秒)。長い文書の条件は、1 回が数秒かかるので長めにする。
PHASE_SECONDS = 10.0
LONG_PHASE_SECONDS = 20.0
# 条件の間に置く時間(秒)。直前の負荷(OpenSearch のごみの回収・429 の回復)を持ち越さないため。
# 5 MiB 級の文書を読んだ後は、ヒープが空くまで長めに置く。
COOL_DOWN_SECONDS = 5.0
LONG_COOL_DOWN_SECONDS = 15.0
# 「単独」の実行の、要求と要求の間(秒)。背中合わせに送り続けると、小さな文書でも OpenSearch の
# ヒープ(512 MB)が埋まって 429 になる(設計 B-4 の実測。1 秒に 2 要求なら 0 件)。単独の基準値は、
# 利用者が 1 人で操作する速さ(間を空けた逐次)で測り、背中合わせの値は別の条件として測る。
SINGLE_PACE_SECONDS = 0.5
# Admin・`/healthz` を測るスレッドの間隔(秒)。
PROBE_INTERVAL_SECONDS = 0.2
SEARCH_CONCURRENCIES = (4, 8, 16)
# Admin の `opensearch` 区分の同時実行の上限は 16(common/concurrency.py)。
ADMIN_CONCURRENCIES = (4, 8, 16)
BASELINE_REPETITIONS = 30
SMALL_DOCUMENT_COUNT = 300
SMALL_QUERY = "手順"
MIB = 1024 * 1024
# 5 MiB 級の文書の段階(1 件あたりの UTF-8 バイト数、件数)。日本語の文章と英語の文章を半分ずつ。
LONG_STAGES = ((1 * MIB, 4), (5 * MIB, 4), (5 * MIB, 10), (5 * MIB, 20))
LONG_KINDS = ("ja_prose", "ascii_prose")
# 段階が「不安定」と判断する応答時間(ミリ秒)。これを超えたら段階を上げない(合否ではない)。
STAGE_UNSTABLE_P95_MS = 30_000
HTTP_TIMEOUT_SECONDS = 120.0


# --- 負荷の部品 ---


@dataclass(frozen=True)
class Sample:
    elapsed_ms: float
    status: int  # 0 は HTTP の層の失敗(タイムアウト・接続エラー)
    unavailable: bool  # 503 `unavailable`・`retryable=true`
    response_bytes: int
    error: str | None = None

    @property
    def acceptable(self) -> bool:
        """200、または(429 由来かの裏付けは後で行う)503 `unavailable`。"""
        return self.status == 200 or self.unavailable


def timed_call(call: Callable[[], httpx.Response]) -> Sample:
    started = time.perf_counter()
    try:
        response = call()
    except httpx.HTTPError as error:
        elapsed_ms = (time.perf_counter() - started) * 1000
        return Sample(elapsed_ms, 0, False, 0, type(error).__name__)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return Sample(
        elapsed_ms,
        response.status_code,
        is_unavailable_response(response),
        len(response.content),
    )


@dataclass(frozen=True)
class Group:
    """同じ種類の要求を送るワーカーの組。`workers` 本が `call` を背中合わせに繰り返す。"""

    name: str
    workers: int
    call: Callable[[], httpx.Response]
    pause_seconds: float = 0.0


def run_phase(groups: Sequence[Group], duration_seconds: float) -> dict[str, list[Sample]]:
    """`duration_seconds` の間、すべての組のワーカーを同時に走らせる(始めた要求は終わるまで待つ)。"""
    results: dict[str, list[Sample]] = {group.name: [] for group in groups}
    lock = threading.Lock()
    deadline = time.monotonic() + duration_seconds

    def worker(group: Group) -> None:
        while time.monotonic() < deadline:
            sample = timed_call(group.call)
            with lock:
                results[group.name].append(sample)
            if group.pause_seconds > 0:
                time.sleep(group.pause_seconds)

    threads = [
        threading.Thread(target=worker, args=(group,), daemon=True)
        for group in groups
        for _ in range(group.workers)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def describe(samples: Sequence[Sample], duration_seconds: float) -> dict[str, Any]:
    """200 の応答時間の分布、状態コードの内訳、1 秒あたりの完了数、応答サイズの中央値。"""
    ok = [sample for sample in samples if sample.status == 200]
    statuses = Counter(
        sample.error or (f"{sample.status}_unavailable" if sample.unavailable else sample.status)
        for sample in samples
    )
    sizes = sorted(sample.response_bytes for sample in ok)
    return {
        "requests": len(samples),
        "statuses": {str(key): count for key, count in sorted(statuses.items(), key=str)},
        "per_second": round(len(samples) / duration_seconds, 2),
        "latency_of_200": summarize_ms([sample.elapsed_ms for sample in ok]),
        "response_bytes_median": sizes[len(sizes) // 2] if sizes else None,
    }


@dataclass
class Environment:
    """測定が使う部品(クライアントは 1 つを共有し、接続の上限を大きくしておく)。"""

    admin: AdminApi
    search: SearchApi
    observer: RejectionObserver
    logs: ApiLogReader
    probe: OpenSearchProbe
    cluster: dict[str, Any] = field(default_factory=dict)

    def admin_group(self, workers: int, *, pause_seconds: float = 0.0) -> Group:
        return Group("admin_ep01", workers, self.admin.list_sources, pause_seconds)

    def healthz_group(self) -> Group:
        return Group("healthz", 1, self.admin.healthz, PROBE_INTERVAL_SECONDS)

    def admin_probe_group(self) -> Group:
        return self.admin_group(1, pause_seconds=PROBE_INTERVAL_SECONDS)


def run_measured_phase(
    environment: Environment,
    what: str,
    groups: Sequence[Group],
    duration_seconds: float,
    *,
    sample_containers: bool = False,
    cool_down_seconds: float = COOL_DOWN_SECONDS,
) -> tuple[dict[str, Any], dict[str, list[Sample]]]:
    """1 つの条件を測り、`[observed]` に出す。応答は 200 か 429 由来の 503 だけであることを確認する。

    返り値は、`[observed]` と同じ内容の辞書と、組ごとのサンプル。
    """
    before = environment.observer.snapshot()
    states_before = {service: container_run_state(service) for service in ("api", "opensearch")}
    if sample_containers:
        with ContainerStatsSampler() as sampler:
            results = run_phase(groups, duration_seconds)
        containers = {service: sampler.summary(service) for service in ("api", "opensearch")} | {
            "sampling_interval_secs_median": sampler.median_interval_secs()
        }
    else:
        results = run_phase(groups, duration_seconds)
        containers = {}
    unavailable_count = sum(
        sample.unavailable for samples in results.values() for sample in samples
    )
    delta = assert_unavailable_is_429(
        unavailable_count, environment.observer, before, what, allow_timeouts=True
    )
    states_after = {service: container_run_state(service) for service in ("api", "opensearch")}

    unexpected = [
        (name, sample.status, sample.error)
        for name, samples in results.items()
        for sample in samples
        if not sample.acceptable
    ]
    summary: dict[str, Any] = {
        "duration_seconds": duration_seconds,
        "groups": {
            group.name: {
                "workers": group.workers,
                **describe(results[group.name], duration_seconds),
            }
            for group in groups
        },
        "final_failures_status_429_in_api_log": delta.final_failures_429,
        "final_failures_timeout_in_api_log": delta.final_failures_timeout,
        "final_failures_other_in_api_log": delta.final_failures_other,
        # 429 の行数 - 503 の件数。余り(正)は、応答が 503 になっていない失敗(クライアントが待ちきれず
        # 切った要求など)か、ほかのクライアントの失敗。負は、429 でなく読み取りのタイムアウトが 503 の
        # 一部を占めたとき。
        "status_429_lines_minus_503_responses": delta.final_failures_429 - unavailable_count,
        "opensearch_search_rejected_delta": delta.search_rejected,
        "opensearch_breaker_tripped_delta": delta.breaker_tripped,
        "opensearch_http_total_opened_delta": delta.http_total_opened,
        "containers_before_after": {"before": states_before, "after": states_after},
    }
    if containers:
        summary["containers"] = containers
    observed(what, summary)
    assert not unexpected, (
        f"{what}: {len(unexpected)} responses were neither 200 nor a 503 caused by 429 "
        f"(first: {unexpected[:3]})"
    )
    time.sleep(cool_down_seconds)
    return summary, results


# --- フィクスチャ ---


@pytest.fixture(scope="module")
def environment(
    opensearch: OpenSearchProbe,
    admin_sign_in: AdminSignIn,
) -> Iterator[Environment]:
    limits = httpx.Limits(max_connections=128, max_keepalive_connections=128)
    with httpx.Client(
        base_url=ADMIN_API_URL,
        timeout=HTTP_TIMEOUT_SECONDS,
        limits=limits,
        headers=admin_sign_in.session.headers,
    ) as client:
        logs = ApiLogReader()
        environment = Environment(
            admin=AdminApi(client),
            search=SearchApi(client),
            observer=RejectionObserver(opensearch, logs),
            logs=logs,
            probe=opensearch,
        )
        observed(
            "measurement environment",
            {
                "opensearch_cluster_health": opensearch.cluster_health().get("status"),
                "api_container": container_run_state("api"),
                "opensearch_container": container_run_state("opensearch"),
            },
        )
        yield environment


SMALL_SENTENCES = (
    "検索の手順は、まず対象のデータソースを選びます。",
    "申請の承認は、担当者が内容を確認してから行います。",
    "経理の締め日は毎月末で、精算は翌月の五日までに済ませます。",
    "社内の文書は、更新日時の新しいものから順に表示されます。",
    "障害が起きたときは、管理者が状況を確認して復旧を進めます。",
    "新しい設定を反映するには、サービスの再起動が必要になることがあります。",
    "出張の費用は、領収書を添えて月ごとにまとめて申請してください。",
    "セキュリティの方針は、年に一度、全社で見直しを行っています。",
)


def small_document(index: int) -> SyntheticDocument:
    """約 1 KB(日本語で 300 文字前後)の社内文書風の文書。すべて `SMALL_QUERY` に当たる。"""
    rng = random.Random(index)
    sentences = [f"文書{index}の手順を説明します。", *rng.choices(SMALL_SENTENCES, k=8)]
    return SyntheticDocument(
        external_id=f"small-{index}.txt",
        title=f"小さな文書 {index}",
        content="".join(sentences),
        source_updated_at=datetime(2026, 12, 1, tzinfo=UTC),
    )


@pytest.fixture(scope="module")
def small_source_id(synthetic_documents: SyntheticDocumentWriter) -> Iterator[str]:
    """通常サイズ(約 1 KB)の合成文書 `SMALL_DOCUMENT_COUNT` 件(Search の負荷の相手)。"""
    with synthetic_documents.owned_source("measure-small") as source_id:
        synthetic_documents.write(
            source_id, [small_document(index) for index in range(SMALL_DOCUMENT_COUNT)]
        )
        yield source_id


def small_search_group(environment: Environment, source_id: str, workers: int) -> Group:
    return Group(
        "search_small",
        workers,
        lambda: environment.search.search_documents(
            q=SMALL_QUERY, source_ids=[source_id], limit=20
        ),
    )


# --- SIT-110 〜 SIT-112(通常サイズの文書) ---


def test_baseline_without_search_load(environment: Environment, small_source_id: str) -> None:
    """【何を確認するか】(SIT-110。0003 R2 の 1 行目)
    Search 負荷なしの Admin(代表の読み取り EP = EP-01 のソース一覧)・`/healthz`・Search の基準の応答時間。

    【前提と手順】
    前提: 約 1 KB の合成文書 300 件(`it-search-measure-small-...`)。ほかの要求は送らない。
    手順: EP-01・`/healthz`・SEP-01(`q`=手順・`limit`=20)を、それぞれ 30 回、逐次に呼ぶ(0.1 秒おき)。

    【期待する結果とその根拠】
    合否なし。応答はすべて 200(429 由来の 503 は裏付けつきで許容)。値は `[observed]` に記録する。
    """
    calls: dict[str, Callable[[], httpx.Response]] = {
        "admin_ep01": environment.admin.list_sources,
        "healthz": environment.admin.healthz,
        "search_small": lambda: environment.search.search_documents(
            q=SMALL_QUERY, source_ids=[small_source_id], limit=20
        ),
    }
    before = environment.observer.snapshot()
    results: dict[str, list[Sample]] = {name: [] for name in calls}
    started = time.monotonic()
    for _ in range(BASELINE_REPETITIONS):
        for name, call in calls.items():
            results[name].append(timed_call(call))
            time.sleep(0.1)
    duration_seconds = time.monotonic() - started
    unavailable_count = sum(s.unavailable for samples in results.values() for s in samples)
    delta = assert_unavailable_is_429(
        unavailable_count, environment.observer, before, "baseline", allow_timeouts=True
    )
    observed(
        "SIT-110 baseline (no load; sequential; 30 each; 0.1s apart)",
        {name: describe(samples, duration_seconds) for name, samples in results.items()}
        | {"final_failures_status_429_in_api_log": delta.final_failures_429},
    )
    assert all(s.acceptable for samples in results.values() for s in samples)


def test_search_concurrency_and_its_effect_on_admin_and_healthz(
    environment: Environment, small_source_id: str
) -> None:
    """【何を確認するか】(SIT-111。0003 R2 の 2 行目)
    Search の同時実行を 4・8・16 にしたときの、Search の応答時間・429(503)の件数と、その最中の Admin
    (EP-01)・`/healthz` の応答時間。

    【前提と手順】
    前提: SIT-110 と同じ合成文書。
    手順: 同時実行数ごとに、Search(`q`=手順・`limit`=20)のワーカーが `PHASE_SECONDS`(10 秒)背中合わせに
    要求を送る。同じ間、別のスレッドが 0.2 秒おきに EP-01 と `/healthz` を 1 回ずつ測る。

    【期待する結果とその根拠】
    合否なし。応答は 200 か、429 由来と裏付けられた 503 だけ(それ以外は失敗)。値は `[observed]`。
    """
    for workers in SEARCH_CONCURRENCIES:
        run_measured_phase(
            environment,
            f"SIT-111 search workers={workers} (+ Admin EP-01 and /healthz probes every 0.2s)",
            [
                small_search_group(environment, small_source_id, workers),
                environment.admin_probe_group(),
                environment.healthz_group(),
            ],
            PHASE_SECONDS,
        )


def test_search_16_with_admin_concurrency_and_connection_reopening(
    environment: Environment, small_source_id: str
) -> None:
    """【何を確認するか】(SIT-112。0003 R2 の 3 行目。SAA-U-5・10・HO-83)
    Search を 16 同時に送りながら Admin(EP-01)も同時に送ったとき(Admin の `opensearch` 区分の上限 16
    まで)の Admin の応答時間・失敗と、OpenSearch への接続の作り直しの観測。

    【前提と手順】
    前提: SIT-110 と同じ合成文書。読み取り用クライアントのプールは 16 本(`block=False`)で、Search の
    16 と Admin の最大 16 が重なると、プールを超えた分は接続を作り直す(SC 10.2)。
    手順: (1) 無負荷の `PHASE_SECONDS`(10 秒)の `total_opened` の増加(背景の接続。基準)。(2) Admin
    だけ 16 同時(比較用)。(3) Search 16 + Admin 4・8・16。各条件で `/healthz` も測る。

    【期待する結果とその根拠】
    合否なし。応答は 200 か、429 由来と裏付けられた 503 だけ。接続の作り直しは、urllib3 の警告が
    ログに出ないため(`urllib3` ロガーは ERROR 以上に固定)、`total_opened` の増加で観測する。
    """
    before_idle = environment.probe.rejection_counters()
    time.sleep(PHASE_SECONDS)
    idle_opened = environment.probe.rejection_counters().http_total_opened - (
        before_idle.http_total_opened
    )
    observed(
        "SIT-112 idle (no load) OpenSearch http.total_opened increase",
        {"duration_seconds": PHASE_SECONDS, "total_opened_delta": idle_opened},
    )

    pool_full_before = environment.logs.count_lines_containing("Connection pool is full")
    run_measured_phase(
        environment,
        "SIT-112 admin only workers=16 (no search load)",
        [environment.admin_group(16), environment.healthz_group()],
        PHASE_SECONDS,
    )
    for admin_workers in ADMIN_CONCURRENCIES:
        run_measured_phase(
            environment,
            f"SIT-112 search workers=16 + admin workers={admin_workers}",
            [
                small_search_group(environment, small_source_id, 16),
                environment.admin_group(admin_workers),
                environment.healthz_group(),
            ],
            PHASE_SECONDS,
        )
    pool_full_lines = (
        environment.logs.count_lines_containing("Connection pool is full") - pool_full_before
    )
    observed(
        "SIT-112 urllib3 'Connection pool is full, discarding connection' lines in the api log",
        {
            "lines": pool_full_lines,
            "note": "urllib3 logger is fixed at ERROR (logging_setup), so 0 here is not evidence "
            "that no connection was discarded; see total_opened above",
        },
    )


# --- SIT-113・114(5 MiB 級の文書) ---


@dataclass(frozen=True)
class LongCorpus:
    """負荷の相手にした 5 MiB 級の文書(日本語の文章と英語の文章を半分ずつ)。"""

    source_id: str
    utf8_bytes_each: int
    document_ids: tuple[str, ...]
    stages_observed: tuple[dict[str, Any], ...]

    @property
    def count(self) -> int:
        return len(self.document_ids)


def write_long_stage(
    writer: SyntheticDocumentWriter, stack: ExitStack, utf8_bytes: int, count: int
) -> tuple[str, tuple[str, ...]]:
    """`count` 件(日本語・英語の半々。本文は種類ごとに同じ)を専用の `source_id` に書く。"""
    texts = {kind: make_long_text(kind, utf8_bytes) for kind in LONG_KINDS}
    source_id = stack.enter_context(writer.owned_source(f"measure-long-{count}"))
    documents = [
        SyntheticDocument(
            external_id=f"long-{index}.txt",
            title=f"長い文書 {index}",
            content=texts[LONG_KINDS[index % len(LONG_KINDS)]].content,
            source_updated_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
        for index in range(count)
    ]
    return source_id, tuple(writer.write(source_id, documents))


def worst_case_group(
    environment: Environment, source_id: str, workers: int, *, pause_seconds: float = 0.0
) -> Group:
    """0004 S2 の最悪ケース: キーワードなし・ハイライトあり・`limit=100`(`source_ids` は専用の 1 つ)。"""
    return Group(
        "search_worst_case",
        workers,
        lambda: environment.search.search_documents(source_ids=[source_id], limit=100),
        pause_seconds,
    )


@pytest.fixture(scope="module")
def long_corpus(
    environment: Environment, synthetic_documents: SyntheticDocumentWriter
) -> Iterator[LongCorpus]:
    """段階的に増やした 5 MiB 級の文書。安定した最後の段階を返し、テストの最後に消す。

    段階ごとに最悪ケースの単独実行(`LONG_PHASE_SECONDS` 秒、1 ワーカー、要求の間を
    `SINGLE_PACE_SECONDS` 空ける)を測り、200 以外(429 由来の 503 を含む)・再起動・OOM・応答時間が
    `STAGE_UNSTABLE_P95_MS` 超なら「不安定」とし、その段階を捨てて直前の段階を使う(段階を上げるのを
    やめてよいのは、この判定のときだけ)。1 段目が不安定なら、直前の段階がないので、その段階を使う。

    裏付けのない 503・500・接続断(0004 S1 の違反)、文書の書き込みの失敗、書き込みの安全条件の拒否は、
    段階を止める理由にせず、そのまま例外にして失敗させる。

    HTTP 層の失敗(クライアントのタイムアウト・接続エラー。`status=0`)も、「不安定」ではなく失敗
    (`AssertionError`)のままにする。これは意図した扱い: 応答が 200 以外になったことは「不安定」の
    判定に使えるが、応答が返らない失敗は 429 由来と裏付けられず(0004 S1)、その段階が過負荷なのか
    スタックの異常なのかを区別できない。裏付けのない失敗を「不安定」として吸収すると、実測の
    失敗が隠れるので、失敗として止める。
    """
    final_stack = ExitStack()
    final: tuple[str, tuple[str, ...], int] | None = None
    stages_observed: list[dict[str, Any]] = []
    try:
        for utf8_bytes, count in LONG_STAGES:
            stage_stack = ExitStack()
            what = (
                f"SIT-114 stage {utf8_bytes // MIB} MiB x {count} docs: worst case, "
                f"single worker paced {SINGLE_PACE_SECONDS}s"
            )
            try:
                source_id, document_ids = write_long_stage(
                    synthetic_documents, stage_stack, utf8_bytes, count
                )
                summary, results = run_measured_phase(
                    environment,
                    what,
                    [
                        worst_case_group(
                            environment, source_id, 1, pause_seconds=SINGLE_PACE_SECONDS
                        ),
                        environment.admin_probe_group(),
                        environment.healthz_group(),
                    ],
                    LONG_PHASE_SECONDS,
                    sample_containers=True,
                    cool_down_seconds=LONG_COOL_DOWN_SECONDS,
                )
            except BaseException:
                stage_stack.close()
                raise
            worst = describe(results["search_worst_case"], LONG_PHASE_SECONDS)
            states = summary["containers_before_after"]
            p95 = worst["latency_of_200"].get("p95_ms", float("inf"))
            unstable_reasons = [
                reason
                for reason, is_unstable in (
                    (
                        f"statuses {sorted(worst['statuses'])} are not only 200",
                        set(worst["statuses"]) != {"200"},
                    ),
                    (
                        f"container state changed {states['before']} -> {states['after']}",
                        states["before"] != states["after"],
                    ),
                    (
                        f"p95 {p95} ms exceeds {STAGE_UNSTABLE_P95_MS} ms",
                        p95 > STAGE_UNSTABLE_P95_MS,
                    ),
                )
                if is_unstable
            ]
            stages_observed.append(
                {
                    "stage": [utf8_bytes // MIB, count],
                    "stable": not unstable_reasons,
                    "unstable_reasons": unstable_reasons,
                    "worst_case_single": worst,
                    "per_hit_ms_p50": round(worst["latency_of_200"].get("p50_ms", 0) / count, 1),
                }
            )
            if unstable_reasons and final is not None:
                stage_stack.close()
                observed("SIT-114 stage judged unstable; the ascent ends here", stages_observed[-1])
                break
            final_stack.close()
            final_stack = stage_stack
            final = (source_id, document_ids, utf8_bytes)
            if unstable_reasons:
                # 直前の段階がないので、この段階を測定の相手にする(値への assertion は置かない)。
                observed(
                    "SIT-114 the first stage was unstable; it is used as the corpus anyway",
                    stages_observed[-1],
                )
                break
        assert final is not None, "LONG_STAGES must not be empty"
        yield LongCorpus(
            source_id=final[0],
            utf8_bytes_each=final[2],
            document_ids=final[1],
            stages_observed=tuple(stages_observed),
        )
    finally:
        final_stack.close()


def test_parallel_fetch_and_search_of_5mib_documents(
    environment: Environment, long_corpus: LongCorpus
) -> None:
    """【何を確認するか】(SIT-113。0003 R2 の 4 行目)
    5 MiB 級の文書の並列の取得(SEP-02)・検索(SEP-01。キーワードあり・ハイライトあり)での、api と
    OpenSearch の CPU・メモリと、その最中の `/healthz`・Admin(EP-01)の応答時間。

    【前提と手順】
    前提: `long_corpus` が、段階的に増やして安定した最後の段階の文書(日本語・英語の半々。件数・サイズは
    `[observed]` の `SIT-113 corpus`)。
    手順: 条件ごとに `LONG_PHASE_SECONDS`(20 秒)、(a) 取得 4 同時、(b) 取得 8 同時、(c) 検索 4 同時、
    (d) 検索 8 同時、(e) 取得 4 + 検索 4。取得は文書をランダムに選んで既定の範囲(先頭 10,000 コード
    ポイント)、検索は `q`=中央の当たりの語(日本語の文章・英語の文章の文書のどちらかをランダムに選ぶ)。`docker stats --no-stream` を繰り返してサンプリングする
    (1 回 1〜2 秒。間隔の中央値を記録)。

    【期待する結果とその根拠】
    合否なし。応答は 200 か、429 由来と裏付けられた 503 だけ。値は `[observed]`。
    """
    observed(
        "SIT-113 corpus",
        {
            "documents": long_corpus.count,
            "utf8_bytes_each": long_corpus.utf8_bytes_each,
            "ascent": list(long_corpus.stages_observed),
        },
    )
    environment_probe_groups = [environment.admin_probe_group(), environment.healthz_group()]
    middle_markers = [LONG_TEXT_MARKERS[kind]["middle"] for kind in LONG_KINDS]

    def fetch_group(workers: int) -> Group:
        return Group(
            "fetch_default_range",
            workers,
            lambda: environment.search.fetch_document(random.choice(long_corpus.document_ids)),
        )

    def search_group(workers: int) -> Group:
        return Group(
            "search_keyword_with_highlight",
            workers,
            lambda: environment.search.search_documents(
                q=random.choice(middle_markers), source_ids=[long_corpus.source_id]
            ),
        )

    conditions = (
        ("fetch workers=4", [fetch_group(4)]),
        ("fetch workers=8", [fetch_group(8)]),
        ("search workers=4", [search_group(4)]),
        ("search workers=8", [search_group(8)]),
        ("fetch workers=4 + search workers=4", [fetch_group(4), search_group(4)]),
    )
    for label, groups in conditions:
        run_measured_phase(
            environment,
            f"SIT-113 {label} (+ Admin EP-01 and /healthz probes every 0.2s)",
            [*groups, *environment_probe_groups],
            LONG_PHASE_SECONDS,
            sample_containers=True,
            cool_down_seconds=LONG_COOL_DOWN_SECONDS,
        )


def test_worst_case_5mib_without_keyword_limit_100(
    environment: Environment, long_corpus: LongCorpus
) -> None:
    """【何を確認するか】(SIT-114。0004 S2 の最悪ケース。SAA-U-4。S の SAPI-U-11・U-14)
    5 MiB 級の文書・キーワードなし・ハイライトあり・`limit=100` の、単独の実行と、Search 同時実行
    4・8・16 での所要時間・429(503。S1 の区別つき)・応答サイズ・api の CPU・メモリと、その最中の
    Admin(EP-01)・`/healthz` の応答時間。

    【前提と手順】
    前提: `long_corpus`(段階的に増やして安定した最後の段階)。`limit=100` を満たす 100 件の 5 MiB 級
    文書(約 500 MiB)は、Docker のメモリ(約 4 GB)では投入できないので、投入できた件数(`documents`)で
    測る。段階ごとの単独の値(`stages_observed`)と、1 ヒットあたりの値(中央値 / 件数)も記録する。
    手順: `source_ids` を専用の 1 つ、`q` なし、`limit=100` の SEP-01 を、(a) 単独(要求の間を 0.5 秒空ける。
    基準)、(b) 単独の背中合わせ、(c) 背中合わせの 4・8・16 同時で、`LONG_PHASE_SECONDS`(20 秒)
    繰り返す。同じ間に Admin・`/healthz` も測る。

    【期待する結果とその根拠】
    合否なし。応答は 200 か、429 由来と裏付けられた 503 だけ。**`limit=100` の全件が 5 MiB 級の場合の
    値は、投入できた件数での実測から外挿した推定**で、`[observed]` に「estimate」と明記する。
    """
    count = long_corpus.count
    observed(
        "SIT-114 corpus (documents that fit; limit=100 would need 100 documents)",
        {"documents": count, "utf8_bytes_each": long_corpus.utf8_bytes_each},
    )
    results_by_condition: dict[str, dict[str, Any]] = {}
    conditions = (
        ("single paced", 1, SINGLE_PACE_SECONDS),
        ("single back-to-back", 1, 0.0),
        *((f"workers={workers} back-to-back", workers, 0.0) for workers in SEARCH_CONCURRENCIES),
    )
    for label, workers, pause_seconds in conditions:
        summary, _ = run_measured_phase(
            environment,
            f"SIT-114 worst case {label} documents={count} "
            f"x {long_corpus.utf8_bytes_each // MIB} MiB (+ Admin EP-01 and /healthz probes)",
            [
                worst_case_group(
                    environment, long_corpus.source_id, workers, pause_seconds=pause_seconds
                ),
                environment.admin_probe_group(),
                environment.healthz_group(),
            ],
            LONG_PHASE_SECONDS,
            sample_containers=True,
            cool_down_seconds=LONG_COOL_DOWN_SECONDS,
        )
        results_by_condition[label] = summary["groups"]["search_worst_case"]

    single = results_by_condition["single paced"]
    p50_ms = single["latency_of_200"].get("p50_ms")
    response_bytes = single["response_bytes_median"]
    if p50_ms is not None and response_bytes is not None:
        observed(
            "SIT-114 ESTIMATE (extrapolated linearly from the measured single run; not measured)",
            {
                "basis": f"{count} documents x {long_corpus.utf8_bytes_each // MIB} MiB, "
                f"single worker paced {SINGLE_PACE_SECONDS}s, p50 {p50_ms} ms, "
                f"response {response_bytes} bytes",
                "per_hit_ms": round(p50_ms / count, 1),
                "per_hit_response_bytes": round(response_bytes / count),
                "estimate_for_limit_100_all_long_ms": round(p50_ms / count * 100),
                "estimate_for_limit_100_all_long_response_bytes": round(
                    response_bytes / count * 100
                ),
            },
        )


UNBROKEN_DOCUMENTS = 4
UNBROKEN_CONDITIONS = (
    ("single paced", 1, SINGLE_PACE_SECONDS),
    ("workers=4 back-to-back", 4, 0.0),
)


def test_worst_case_digest_of_unbroken_5mib_bodies(
    environment: Environment, synthetic_documents: SyntheticDocumentWriter
) -> None:
    """【何を確認するか】(SIT-115。P6b の発見事項の影響の実測。0004 S2 の最悪ケースの別の形)
    区切りのない同じ文字種の連続(漢字だけの 5 MiB 級の本文)は、OpenSearch の断片が本文全体になる。
    API は `digest` の 1 断片を 300 コードポイントに切る(SC 5.4)ので、応答は本文の大きさに比例しない
    が、OpenSearch のハイライトの処理と OpenSearch → api の転送量は減らない。キーワードなし・ハイライト
    あり・`limit=100` の検索で、その応答の大きさ・所要時間・api の CPU・メモリを測る。

    【前提と手順】
    前提: 漢字だけの連続(約 5 MiB。約 175 万コードポイント)の合成文書 `UNBROKEN_DOCUMENTS`(4)件。
    OpenSearch の断片は 1 件あたり約 5 MiB(UTF-8)になるが、`digest` は 300 コードポイントになる。
    手順: `source_ids` を専用の 1 つ、`q` なし、`limit=100` の SEP-01 を、単独(間を 0.5 秒空ける)と、
    背中合わせの同時実行 4 で、`LONG_PHASE_SECONDS`(20 秒)繰り返す。同じ間に Admin・`/healthz` も測る。

    【期待する結果とその根拠】
    合否なし。応答は 200 か、429 由来と裏付けられた 503 だけ。値(応答サイズ・所要時間・CPU・メモリ)は
    `[observed]`。件数は Docker のメモリ(約 4 GB)で投入・応答できる範囲に抑えた値で、`limit=100` の
    全件がこの形の場合は測っていない。測定の後に、1 回だけ `digest` の断片の長さと応答の大きさを
    `[observed]` に記録する(値への assertion は置かない。300 以下かどうかは `test_85_search_long_text.py` と
    `test_80_search.py` の SIT-87 が確かめる。切り出しの CPU 時間は、SIT-115 の api の CPU の値で見る。
    SAA-U-13 (5))。
    """
    text = make_long_text("ja_unbroken", 5 * MIB)
    with synthetic_documents.owned_source("measure-unbroken") as source_id:
        synthetic_documents.write(
            source_id,
            [
                SyntheticDocument(
                    external_id=f"unbroken-{index}.txt",
                    title=f"漢字だけの連続 {index}",
                    content=text.content,
                    source_updated_at=datetime(2026, 12, 1, tzinfo=UTC),
                )
                for index in range(UNBROKEN_DOCUMENTS)
            ],
        )
        for label, workers, pause_seconds in UNBROKEN_CONDITIONS:
            run_measured_phase(
                environment,
                f"SIT-115 unbroken kanji bodies {label} documents={UNBROKEN_DOCUMENTS} "
                "x 5 MiB, no keyword, limit=100 (+ Admin EP-01 and /healthz probes)",
                [
                    worst_case_group(environment, source_id, workers, pause_seconds=pause_seconds),
                    environment.admin_probe_group(),
                    environment.healthz_group(),
                ],
                LONG_PHASE_SECONDS,
                sample_containers=True,
                cool_down_seconds=LONG_COOL_DOWN_SECONDS,
            )
        record_digest_lengths(environment, source_id)


def record_digest_lengths(environment: Environment, source_id: str) -> None:
    """`digest` の断片の長さと応答の大きさを 1 回記録する(値には assertion を置かない)。"""
    response = environment.search.search_documents(source_ids=[source_id], limit=100)
    if response.status_code != 200:
        observed("SIT-115 digest lengths (not recorded)", {"status_code": response.status_code})
        return
    fragment_lengths = [
        len(fragment) for item in response.json()["items"] for fragment in item["digest"]
    ]
    observed(
        "SIT-115 digest fragment lengths and response size",
        {
            "items": len(response.json()["items"]),
            "max_fragment_code_points": max(fragment_lengths, default=0),
            "response_bytes": len(response.content),
        },
    )
