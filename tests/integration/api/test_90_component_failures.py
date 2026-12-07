"""AIT-90〜AIT-93: コンポーネントの停止と復旧(Crawler・Indexer・OpenSearch・web)。

目的:
    実 Crawler・実 Indexer・実 OpenSearch・実 `web` のコンテナを止めたとき、Admin API の応答が設計どおりに
    変わり(読み取りは継続し、書き込みだけが失敗する。admin-api 10.1・10.2)、サービスを戻した後に
    元の動作へ復旧することを確かめる。
      - AIT-90: Crawler 停止。EP-03〜08 が 503 `crawler_unreachable`、EP-13 の `crawler` が `abnormal`、
        それ以外の EP は通常どおり。復旧後にクロールが成功する
      - AIT-91: Indexer 停止。api の読み取り・操作には影響がなく、停止中に始めたクロール・ソース削除が
        Crawler の側で失敗する(部分失敗)。復旧後の再実行で完了する(ソース削除の再実行は、失敗した削除
        ジョブの ID を `rerun_of` に付けて行い、誤った ID は拒否される)
      - AIT-92: OpenSearch 停止。読み取りの EP が 503 `unavailable`、EP-13 の `opensearch` が
        `abnormal`、EP-06 が 503。復旧後に読み取りとクロールが戻る
      - AIT-93: web 停止。api が `web` の `/admin/` を確認できず EP-13 の `web` だけが `abnormal`
        になり、それ以外の EP(読み取り)は通常どおり。復旧後に `web` が `normal` に戻る
    Search API(SEP-01〜03)も、同じ停止区間で確かめる(search-api-architecture 13.3 の障害系。新しい停止・
    起動の周回は増やさない。Admin 側の期待値は変えない)。
      - AIT-90・91: Crawler・Indexer の停止は Search に影響しない(3 エンドポイントが正常に応答する)
      - AIT-92: OpenSearch の停止中は 3 エンドポイントが 503 `unavailable`(`retryable=true`)、復旧後に
        3 エンドポイントが正常に応答する
    Search の確認には、停止の前に検索インデックスへ書いた合成文書 1 件(`search_probe_document`。
    `it-search-` で始まる専用の `source_id`)を使う。書き込みの安全条件は support.py の冒頭のとおりで、
    テストの後(停止区間を抜けて復旧した後)に、自分の `source_id` の文書だけを消す。
    単体テストでは、実コンテナの停止(接続拒否・名前解決失敗)で Admin API・Crawler が返す実際の応答と、
    停止中に始めた Job の Crawler 側の終わり方、再起動後の復旧を確認できない。

参照する設計書の章:
    - admin-api-v0.6.md 2.3(エラー code)、2.6(Crawler 写像)、8.1(EP-13)、10.1・10.2(失敗時の振る舞い)
    - admin-api-v0.6.md 3.5(EP-05 の `rerun_of` と 409 `delete_rerun_not_allowed`。AIT-91 の再実行)
    - api-base-design-v0.7.md 9 章の HO-55(EP-13 の `web` 判定は `web` の `/admin/` への HTTP 確認)
    - crawler-architecture-v0.6.md 7.8(Indexer のエラー別の扱い)、8.1・8.3(ソース削除の順と再実行)
    - crawler-architecture-v0.6.md 5.8(起動時の回復)

扱うシナリオ: AIT-90(Crawler)、AIT-91(Indexer)、AIT-92(OpenSearch)、AIT-93(web)

安全策(障害系):
    - 止めてよいのは `loreley-it` の crawler・indexer・opensearch・web の `stop`・`start` だけ(`ComposeControl`。
      許可リスト・プロジェクト名は support.py で固定)。スクリプトが `LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` を
      渡したときだけ動き、pytest を直接実行したときは skip する。
    - 止める区間は `compose_control.stopped(...)` で囲む。テストが途中で失敗しても、区間を抜けるときに
      必ず `start` し、healthy になるまで上限(300 秒)つきで待つ。停止中に始めたジョブも、上限つきで
      終わりまで待つ(止まったままのジョブが後続のテストを塞がないため)。
    - 障害系はこのファイルだけ(最後に実行される)。conftest の各テスト前後のアイドル待ち(EP-09 を読む)は、
      止める区間の外(テストの開始前と、復旧後の終了後)で実行されるので、OpenSearch 停止中に EP-09 が
      読めなくても影響しない。

実機の観測値の記録:
    設計が複数の値を許す箇所(EP-13 の `reason`、EP-06 の 503 の code など)は、どちらでも受け入れ、
    実際の値を `[observed]` つきで標準出力に出す(`-rP` で結果ログに残る)。
"""

from collections.abc import Callable
from typing import Any

from support import (
    COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
    COMPONENT_RECOVERY_TIMEOUT_SECONDS,
    READ_LAG_POLL_INTERVAL_SECONDS,
    READ_LAG_TIMEOUT_SECONDS,
    AdminApi,
    ComposeControl,
    OpenSearchProbe,
    SearchApi,
    SearchProbeDocument,
    SourceDirectory,
    expect_error,
    expect_json,
    fetch_component_states,
    observed,
    poll_until,
    run_crawl,
    source_settings,
    unique_id,
    wait_for_components_normal,
    wait_for_job_terminal,
    wait_for_lock_released,
    wait_for_source_detail,
    wait_for_source_listing,
    wait_for_source_row,
)

# 停止したコンテナへの接続の失敗として設計が許す理由(admin-api 8.1)。Docker は、停止したコンテナの
# 名前を解決できなくなる(名前解決失敗)ことが多いが、環境によっては接続拒否になるので、どちらも許す。
DOWN_REASONS = frozenset({"connection_refused", "name_not_resolved"})
OPTIONAL_COMPONENTS = ("opensearch-dashboards", "embedding", "llm")
ALL_RUNNING_COMPONENTS = ("crawler", "indexer", "opensearch", "api", "web")


def assert_component_down(states: dict[str, dict[str, Any]], component_id: str) -> str:
    """`component_id` が `abnormal` で、`reason` が停止を表す値であることを確かめ、`reason` を返す。"""
    component = states[component_id]
    assert component["state"] == "abnormal", f"{component_id} must be abnormal: {component}"
    assert component["reason"] in DOWN_REASONS, (
        f"{component_id} reason must be one of {sorted(DOWN_REASONS)}: {component}"
    )
    return str(component["reason"])


def assert_components_normal(
    states: dict[str, dict[str, Any]], component_ids: tuple[str, ...]
) -> None:
    for component_id in component_ids:
        component = states[component_id]
        assert (component["state"], component["reason"]) == ("normal", None), (
            f"{component_id} must be normal: {component}"
        )


def assert_optional_components_not_configured(states: dict[str, dict[str, Any]]) -> None:
    for component_id in OPTIONAL_COMPONENTS:
        component = states[component_id]
        assert (component["state"], component["reason"]) == ("not_configured", None), (
            f"{component_id} must stay not_configured: {component}"
        )


def assert_search_api_works(search_api: SearchApi, probe: SearchProbeDocument) -> None:
    """Search の 3 エンドポイントが正常に応答する(SEP-01 は合成文書 1 件、SEP-02 は本文、SEP-03 は 200)。"""
    found = expect_json(search_api.search_documents(source_ids=[probe.source_id]), 200)
    assert [item["document_id"] for item in found["items"]] == [probe.document_id], (
        f"SEP-01 must find the synthetic document: {found}"
    )
    assert found["total"] == 1, f"SEP-01 total: {found}"
    fetched = expect_json(search_api.fetch_document(probe.document_id), 200)
    assert fetched["content"] == probe.content, f"SEP-02 must return the body: {fetched}"
    sources = expect_json(search_api.list_sources(), 200)
    assert isinstance(sources["items"], list), f"SEP-03 must list sources: {sources}"


def assert_search_api_unavailable(search_api: SearchApi, probe: SearchProbeDocument) -> None:
    """OpenSearch が止まっているとき、Search の 3 エンドポイントはすべて 503 `unavailable`・再試行できる。"""
    responses = {
        "SEP-01": search_api.search_documents(source_ids=[probe.source_id]),
        "SEP-02": search_api.fetch_document(probe.document_id),
        "SEP-03": search_api.list_sources(),
    }
    for response in responses.values():
        expect_error(response, 503, "unavailable", expected_retryable=True)


def settings_for_update(directory: SourceDirectory) -> dict[str, Any]:
    """EP-04 の本文(EP-03 の本文から `source_id`・`connector_type` を除いたもの)。"""
    body = source_settings(directory)
    del body["source_id"], body["connector_type"]
    return body


def test_crawler_down_fails_only_the_crawler_calls_and_the_crawl_works_after_recovery(
    api: AdminApi,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    compose_control: ComposeControl,
    registered_source: SourceDirectory,
    search_probe_document: SearchProbeDocument,
) -> None:
    """【何を確認するか】(AIT-90)
    Crawler が止まっている間、Crawler に中継する EP-03〜08 が 503 `crawler_unreachable`
    (`retryable=true`)になり、副作用がなく、OpenSearch だけで答える EP-01・02・09・10・11・12・15 と、
    設定だけで答える EP-14 は 200 のままであること。EP-13 は `crawler` だけが `abnormal` になること。
    Crawler を戻した後、EP-13 が `normal` に戻り、クロールが成功すること。

    【前提と手順】
    前提: 登録済みのソース S(md 1 件をクロール済み)。未登録の `source_id` N。
    手順:
      1. Crawler を止める(`stopped`)。
      2. EP-13 を読む。EP-03(N の登録)・04(S の更新)・05(S の削除)・06(S のクロール)・07(S の
         クロール済みジョブの取消)・08(S のロック解放)を呼ぶ。EP-01・02・09・10・11・12・14・15(`GET /`)を呼ぶ。
      3. Crawler を起動し直し(区間を抜ける)、healthy を待つ。
      4. EP-13 を読み、md を足して EP-06 でクロールする。

    【期待する結果とその根拠】
    - 手順 2: EP-13 は `crawler` が `abnormal`(`reason` は `connection_refused` か `name_not_resolved`)、
      `indexer`・`opensearch`・`api`・`web` が `normal`、任意の 3 つが `not_configured`(B 8.1)。
      EP-03〜08 は 503 `crawler_unreachable`・`retryable=true`(B 2.3・10.2)。書き込みは行われず、
      N は登録されず(EP-02 が 404)、S の設定は `active` のまま文書 1 件が残る。EP-01・02・09・10・11・12・
      14・15 は 200(B 10.1・7.2。EP-15 は Crawler に依存しない)。EP-15 は本文の `status` も 200。
    - 手順 4: EP-13 の 4 つ(`crawler`・`indexer`・`opensearch`・`api`)が `normal`。クロールは `succeeded`
      で、文書が 2 件になる(復旧後に Crawler・Indexer・OpenSearch の連携が元に戻った)。

    【単体テストでは確認できず実機で確認する点】
    実コンテナの停止で api が受ける接続の失敗の分類(EP-13 の `reason`、`crawler_unreachable`)、
    停止中に api の読み取りが影響を受けないこと、Crawler の再起動後の復旧(起動時の回復、api の再接続)。

    【Search API の確認】(search-api-architecture 13.3 の障害系。Admin の期待値は変えない)
    停止中(手順 2 の中)に、停止の前に書いた合成文書(`search_probe_document`)で、Search の 3 エンドポイントが
    正常に応答する: SEP-01 は 200 でその文書 1 件、SEP-02 は 200 でその本文、SEP-03 は 200。Crawler の
    停止は Search に影響しない(Search は OpenSearch だけを読む)。
    """
    stored = registered_source
    stored.write("first.md", b"# first\n\ntext of first\n")
    first_crawl = run_crawl(api, opensearch, stored.source_id)
    wait_for_source_row(
        api,
        stored.source_id,
        lambda row: row["document_count"] == 1,
        what="EP-01 counting the first document",
    )
    unregistered = SourceDirectory(unique_id("ait90-unregistered"))

    with compose_control.stopped("crawler"):
        # 2. EP-13
        states = fetch_component_states(api)
        reason = assert_component_down(states, "crawler")
        observed("AIT-90 EP-13 crawler reason", reason)
        assert_components_normal(states, ("indexer", "opensearch", "api", "web"))
        assert_optional_components_not_configured(states)

        # 2. Crawler に中継する EP は、接続前の失敗(503。再試行できる)
        crawler_calls = {
            "EP-03": api.register_source(source_settings(unregistered)),
            "EP-04": api.update_source(stored.source_id, settings_for_update(stored)),
            "EP-05": api.start_source_delete(stored.source_id),
            "EP-06": api.start_crawl(stored.source_id),
            "EP-07": api.cancel_job(first_crawl["job_id"]),
            "EP-08": api.release_lock(stored.source_id),
        }
        for response in crawler_calls.values():
            expect_error(response, 503, "crawler_unreachable", expected_retryable=True)

        # 2. OpenSearch・設定だけで答える EP は影響を受けない
        reads = {
            "EP-01": api.list_sources(),
            "EP-02": api.get_source(stored.source_id),
            "EP-09": api.list_jobs(source_id=stored.source_id),
            "EP-10": api.get_job(first_crawl["job_id"]),
            "EP-11": api.list_documents(stored.source_id, tab="extract_failed"),
            "EP-12": api.opensearch_cluster(),
            "EP-14": api.meta(),
            "EP-15": api.opensearch_request({"method": "GET", "path": "/"}),
        }
        bodies = {endpoint: expect_json(response, 200) for endpoint, response in reads.items()}
        assert bodies["EP-10"]["status"] == "succeeded", (
            f"EP-10 reads the record: {bodies['EP-10']}"
        )
        assert bodies["EP-02"]["lock"]["state"] == "none", f"no lock is held: {bodies['EP-02']}"
        assert bodies["EP-15"]["status"] == 200, f"EP-15 must reach OpenSearch: {bodies['EP-15']}"

        # 書き込みは行われていない: N は登録されず、S は削除も更新もされていない
        expect_error(api.get_source(unregistered.source_id), 404, "source_config_not_found")
        assert bodies["EP-02"]["status"] == "active", f"S must stay active: {bodies['EP-02']}"
        assert opensearch.count_source_documents(stored.source_id) == 1, "S's document must stay"
        assert opensearch.fetch_lock(stored.source_id) is None, "no job may have been queued"

        # Search は Crawler に依存しない
        assert_search_api_works(search_api, search_probe_document)

    # 3. 復旧: EP-13 が normal に戻る
    states = wait_for_components_normal(api, ("crawler", "indexer", "opensearch", "api"))
    assert_optional_components_not_configured(states)

    # 4. 復旧後のクロール
    stored.write("second.md", b"# second\n\ntext of second\n")
    run_crawl(api, opensearch, stored.source_id)
    detail = wait_for_source_detail(
        api,
        stored.source_id,
        lambda body: body["index"]["document_count"] == 2,
        what="EP-02 counting both documents after the recovery",
    )
    assert detail["lock"]["state"] == "none", f"the lock must be released: {detail['lock']}"


def test_indexer_down_keeps_the_api_alive_and_fails_the_crawl_and_the_deletion_until_recovery(
    api: AdminApi,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    compose_control: ComposeControl,
    registered_source: SourceDirectory,
    make_registered_source: Callable[..., SourceDirectory],
    search_probe_document: SearchProbeDocument,
) -> None:
    """【何を確認するか】(AIT-91)
    Indexer が止まっている間も、api の読み取りと操作は影響を受けず(EP-13 の `indexer` だけが
    `abnormal`)、止まっている間に始めたクロール・ソース削除は Crawler の側で終端(失敗)になること。
    失敗したソース削除は `status=deleting` を残し、起動・更新が 409 `source_deleting` になること。
    Indexer を戻した後、失敗した削除ジョブの ID と違う ID を `rerun_of` に付けたソース削除の再実行(EP-05)は
    409 `delete_rerun_not_allowed` で拒否され(削除は始まらない)、正しい ID を付けたソース削除の再実行(EP-05)・
    クロールの再実行(EP-06)が成功し、失敗していた古いクロールのジョブが再実行できない(`superseded`)に
    変わること。

    【前提と手順】
    前提: 登録済みの 2 つのソース。C(クロール用。md 1 件。未クロール)と D(削除用。md 2 件をクロール済み)。
    手順:
      1. Indexer を止める(`stopped`)。
      2. EP-13 と、EP-01・02・09・10・11・12・14・15(`GET /`)を読む。
      3. (a) C のクロール(EP-06)を起動し、終端まで待つ。EP-10・02 を読む。
      4. (b) D の削除(EP-05)を起動し、終端まで待つ。EP-01・02・04・06・03(同じ内容)・11 を呼ぶ。
      5. Indexer を起動し直し(区間を抜ける)、healthy を待つ。
      6. (c) D の削除(EP-05)を、失敗した削除ジョブとは別のジョブ(D の最初のクロール)の ID を `rerun_of` に
         付けて呼ぶ。EP-02 と、OpenSearch の D のロック・削除ジョブの記録を読む。
      7. (c) D の削除(EP-05)を、失敗した削除ジョブの ID を `rerun_of` に付けて呼ぶ。C のクロール(EP-06)を
         再び起動し、終端まで待つ。EP-02・11・01・10 を読む。

    【期待する結果とその根拠】
    - 手順 2: EP-13 は `indexer` が `abnormal`(`reason` は `connection_refused` か `name_not_resolved`)、
      `crawler`・`opensearch`・`api`・`web` が `normal`(B 10.2)。読み取りの EP は 200。EP-15 は
      本文の `status` も 200(Indexer に依存しない。7.2)。
    - 手順 3(a): 起動(EP-06)は受け付けられる(202。受付は Indexer を呼ばないため。B 10.2)。ジョブは
      Indexer に届かず `failed`(`failure_reason=indexer_unavailable`、`failure_detail` は「Indexer が
      応答しない」を含む。crawler-architecture 7.8)になり、ロックは解放され(EP-02 の `lock.state=none`、
      `last_crawl` はこのジョブ)、`rerunnable=true`・`latest_for_source=true`(B 2.9)。
    - 手順 4(b): 202 で受け付けられ、ジョブは `failed`(`failure_reason=indexer_unavailable`、
      `failure_detail` は「Indexer が応答しない」を含む。順 1 の Indexer の呼び出しが尽きる。
      crawler-architecture 8.1)。D の文書は消えず(2 件)、設定は `deleting` で残る(8.1)。EP-01・02 は
      `status=deleting`・`delete_job` が失敗したジョブ、EP-02 の `lock.state=none`(ロックは解放済み)。EP-04・06 は
      409 `source_deleting`、同じ内容の EP-03 は 409 `source_already_exists`(`details.status=deleting`。
      B 3.3)、EP-11 は 200。
    - 手順 6(c): 409 `delete_rerun_not_allowed`(最新の削除ジョブの ID と一致しない。B 3.5)。Crawler には
      送られず、D は `deleting` のまま、ロックはなく、削除ジョブの記録は手順 4 の 1 件のまま。
    - 手順 7(c): 削除(正しい `rerun_of`)は 202 で受け付けられる(`deleting`・最新の削除ジョブが `failed`。B 3.5)。
      削除・クロールとも `succeeded`。D は EP-02・11 が 404、EP-01 の行・文書・設定がなくなる(8.3 の
      再実行)。C は文書 1 件。手順 3 の失敗ジョブは `rerunnable=false`・`rerun_blocked_reason=superseded`
      (最新の `crawl` ではなくなった。B 2.9)。

    【単体テストでは確認できず実機で確認する点】
    実コンテナの停止での Crawler の失敗の終わり方(`failure_reason`、リトライの尽きる時間、ロックの
    解放)、失敗したソース削除の中間状態(`deleting` と文書の残り)、Indexer 再起動後の再実行での完了。

    【Search API の確認】(search-api-architecture 13.3 の障害系。Admin の期待値は変えない)
    停止中(手順 2 の中)に、停止の前に書いた合成文書(`search_probe_document`)で、Search の 3 エンドポイントが
    正常に応答する(SEP-01 は 200 で 1 件、SEP-02 は 200 で本文、SEP-03 は 200)。Indexer の停止は Search に
    影響しない。
    """
    crawl_source = registered_source
    delete_source = make_registered_source("deletion")
    crawl_source.write("c1.md", b"# c1\n\ntext of c1\n")
    delete_source.write("d1.md", b"# d1\n\ntext of d1\n")
    delete_source.write("d2.md", b"# d2\n\ntext of d2\n")
    first_delete_crawl = run_crawl(api, opensearch, delete_source.source_id)
    assert opensearch.count_source_documents(delete_source.source_id) == 2, (
        "D must have 2 documents"
    )

    with compose_control.stopped("indexer"):
        # 2. api への影響は EP-13 の indexer だけ
        states = fetch_component_states(api)
        reason = assert_component_down(states, "indexer")
        observed("AIT-91 EP-13 indexer reason", reason)
        assert_components_normal(states, ("crawler", "opensearch", "api", "web"))
        assert_optional_components_not_configured(states)
        reads = {
            "EP-01": api.list_sources(),
            "EP-02": api.get_source(crawl_source.source_id),
            "EP-09": api.list_jobs(source_id=crawl_source.source_id),
            "EP-10": api.get_job(first_delete_crawl["job_id"]),
            "EP-11": api.list_documents(crawl_source.source_id, tab="extract_failed"),
            "EP-12": api.opensearch_cluster(),
            "EP-14": api.meta(),
            "EP-15": api.opensearch_request({"method": "GET", "path": "/"}),
        }
        read_bodies = {endpoint: expect_json(r, 200) for endpoint, r in reads.items()}
        assert read_bodies["EP-15"]["status"] == 200, (
            f"EP-15 must reach OpenSearch while the Indexer is down: {read_bodies['EP-15']}"
        )
        assert_search_api_works(search_api, search_probe_document)

        # 3. (a) 停止中に始めたクロール
        crawl_job_id = expect_json(api.start_crawl(crawl_source.source_id), 202)["job_id"]
        wait_for_job_terminal(api, crawl_job_id)
        wait_for_lock_released(opensearch, crawl_source.source_id)
        # `latest_for_source` は検索で読むので、ジョブが最新と見えるまで待ってから断定する。
        # `rerunnable` はそれから導かれる(最新の失敗した `crawl` だけが再実行できる。B 2.9)。
        crawl_job = poll_until(
            lambda: expect_json(api.get_job(crawl_job_id), 200),
            lambda job: (
                job["latest_for_source"] is True
                and job["rerunnable"] is True
                and job["rerun_blocked_reason"] is None
            ),
            timeout_secs=READ_LAG_TIMEOUT_SECONDS,
            poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
            what="EP-10 marking the failed crawl as the latest and rerunnable",
        )
        observed(
            "AIT-91 (a) crawl job",
            {
                "status": crawl_job["status"],
                "failure_reason": crawl_job["failure_reason"],
                "failure_detail": crawl_job["failure_detail"],
                "rerunnable": crawl_job["rerunnable"],
            },
        )
        assert crawl_job["status"] == "failed", f"the crawl cannot reach the Indexer: {crawl_job}"
        assert crawl_job["failure_reason"] == "indexer_unavailable", (
            f"the failure must be told as indexer_unavailable: {crawl_job}"
        )
        assert crawl_job["failure_detail"] is not None, (
            f"a failed job must carry failure_detail: {crawl_job}"
        )
        assert "Indexer が応答しない" in crawl_job["failure_detail"], (
            f"failure_detail must say the Indexer did not respond: {crawl_job}"
        )
        assert crawl_job["rerunnable"] is True, f"a failed latest crawl is rerunnable: {crawl_job}"
        assert crawl_job["rerun_blocked_reason"] is None, f"must not be blocked: {crawl_job}"
        assert crawl_job["latest_for_source"] is True, f"must be the latest: {crawl_job}"
        crawl_detail = wait_for_source_detail(
            api,
            crawl_source.source_id,
            lambda body: (
                body["last_crawl"] is not None and body["last_crawl"]["status"] == "failed"
            ),
            what="EP-02 showing the failed crawl",
        )
        assert crawl_detail["last_crawl"]["job_id"] == crawl_job_id, (
            f"last_crawl must be the failed job: {crawl_detail}"
        )
        assert crawl_detail["lock"]["state"] == "none", (
            f"the failed job released the lock: {crawl_detail['lock']}"
        )

        # 4. (b) 停止中に始めたソース削除
        delete_job_id = expect_json(api.start_source_delete(delete_source.source_id), 202)["job_id"]
        delete_job = wait_for_job_terminal(api, delete_job_id)
        wait_for_lock_released(opensearch, delete_source.source_id)
        observed(
            "AIT-91 (b) delete job",
            {
                "status": delete_job["status"],
                "failure_reason": delete_job["failure_reason"],
                "failure_detail": delete_job["failure_detail"],
                "rerun_blocked_reason": delete_job["rerun_blocked_reason"],
            },
        )
        assert delete_job["status"] == "failed", (
            f"the deletion cannot reach the Indexer: {delete_job}"
        )
        assert delete_job["failure_reason"] == "indexer_unavailable", (
            f"the failure must be told as indexer_unavailable: {delete_job}"
        )
        assert delete_job["failure_detail"] is not None, (
            f"a failed job must carry failure_detail: {delete_job}"
        )
        assert "Indexer が応答しない" in delete_job["failure_detail"], (
            f"failure_detail must say the Indexer did not respond: {delete_job}"
        )

        assert opensearch.count_source_documents(delete_source.source_id) == 2, (
            "D's documents must stay (the Indexer could not delete them)"
        )
        row = wait_for_source_row(
            api,
            delete_source.source_id,
            lambda listed: (
                listed["status"] == "deleting"
                and listed["delete_job"] is not None
                and listed["delete_job"]["status"] == "failed"
            ),
            what="EP-01 showing D as deleting with its failed delete_job",
        )
        assert row["delete_job"]["job_id"] == delete_job_id, (
            f"delete_job must be the failed job: {row}"
        )
        assert row["delete_job"]["status"] == "failed", f"delete_job must be failed: {row}"
        # EP-02 の `delete_job` は検索で読むので、反映を待つ(`status` は ID 指定で即時)
        detail = wait_for_source_detail(
            api,
            delete_source.source_id,
            lambda body: (
                body["delete_job"] is not None and body["delete_job"]["status"] == "failed"
            ),
            what="EP-02 showing D's failed delete_job",
        )
        assert detail["status"] == "deleting", f"EP-02 must show deleting: {detail}"
        assert detail["delete_job"]["job_id"] == delete_job_id, f"delete_job must match: {detail}"
        assert detail["lock"]["state"] == "none", (
            f"the failed job released the lock: {detail['lock']}"
        )
        expect_error(
            api.update_source(delete_source.source_id, settings_for_update(delete_source)),
            409,
            "source_deleting",
            expected_retryable=False,
        )
        expect_error(
            api.start_crawl(delete_source.source_id),
            409,
            "source_deleting",
            expected_retryable=False,
        )
        already_exists = expect_error(
            api.register_source(source_settings(delete_source)),
            409,
            "source_already_exists",
            expected_retryable=False,
        )
        assert already_exists["details"] == {"status": "deleting"}, (
            f"details.status must be deleting: {already_exists}"
        )
        expect_json(api.list_documents(delete_source.source_id, tab="extract_failed"), 200)

    # 5. 復旧
    wait_for_components_normal(api, ("crawler", "indexer", "opensearch", "api"))

    # 6. (c) 失敗した削除ジョブと違う ID での再実行は、Crawler に送られず拒否される
    expect_error(
        api.start_source_delete(delete_source.source_id, rerun_of=first_delete_crawl["job_id"]),
        409,
        "delete_rerun_not_allowed",
        expected_retryable=False,
    )
    still_deleting = expect_json(api.get_source(delete_source.source_id), 200)
    assert still_deleting["status"] == "deleting", f"D must stay deleting: {still_deleting}"
    assert still_deleting["lock"]["state"] == "none", (
        f"the refused rerun must not take the lock: {still_deleting['lock']}"
    )
    assert opensearch.fetch_lock(delete_source.source_id) is None, "no lock may be created"
    delete_job_ids = [
        record["_id"]
        for record in opensearch.job_records_of(delete_source.source_id)
        if record["_source"]["job_type"] == "source_delete"
    ]
    assert delete_job_ids == [delete_job_id], (
        f"the refused rerun must not reach the Crawler (only the failed deletion job exists): "
        f"{delete_job_ids}"
    )

    # 7. (c) 失敗した削除ジョブの ID を付けた再実行と、クロールの再実行
    retried_delete_id = expect_json(
        api.start_source_delete(delete_source.source_id, rerun_of=delete_job_id), 202
    )["job_id"]
    rerun_crawl_id = expect_json(api.start_crawl(crawl_source.source_id), 202)["job_id"]
    retried_delete = wait_for_job_terminal(api, retried_delete_id)
    rerun_crawl = wait_for_job_terminal(api, rerun_crawl_id)
    wait_for_lock_released(opensearch, delete_source.source_id)
    wait_for_lock_released(opensearch, crawl_source.source_id)
    assert retried_delete["status"] == "succeeded", (
        f"the deletion rerun must succeed: {retried_delete['status']} "
        f"{retried_delete['failure_reason']} {retried_delete['failure_detail']}"
    )
    assert rerun_crawl["status"] == "succeeded", (
        f"the crawl rerun must succeed: {rerun_crawl['status']} "
        f"{rerun_crawl['failure_reason']} {rerun_crawl['failure_detail']}"
    )

    expect_error(api.get_source(delete_source.source_id), 404, "source_config_not_found")
    expect_error(
        api.list_documents(delete_source.source_id, tab="extract_failed"),
        404,
        "source_config_not_found",
    )
    wait_for_source_listing(
        api,
        lambda body: delete_source.source_id not in {item["source_id"] for item in body["items"]},
        what=f"EP-01 no longer listing {delete_source.source_id}",
    )
    assert opensearch.count_source_documents(delete_source.source_id) == 0, "D's documents are gone"
    assert opensearch.fetch_source_config(delete_source.source_id) is None, "D's settings are gone"
    crawled = wait_for_source_detail(
        api,
        crawl_source.source_id,
        lambda body: body["index"]["document_count"] == 1,
        what="EP-02 counting C's document",
    )
    assert crawled["status"] == "active", f"C must stay active: {crawled}"

    # `latest_for_source` は検索で読むので、再実行のクロールが反映されるまで待つ
    superseded = poll_until(
        lambda: expect_json(api.get_job(crawl_job_id), 200),
        lambda job: job["latest_for_source"] is False,
        timeout_secs=READ_LAG_TIMEOUT_SECONDS,
        poll_interval_secs=READ_LAG_POLL_INTERVAL_SECONDS,
        what="EP-10 no longer marking the failed crawl as the latest",
    )
    assert (
        superseded["status"],
        superseded["latest_for_source"],
        superseded["rerunnable"],
        superseded["rerun_blocked_reason"],
    ) == ("failed", False, False, "superseded"), (
        f"the failed crawl must be superseded by the rerun: {superseded}"
    )


def test_opensearch_down_fails_the_reads_and_the_crawl_and_everything_recovers(
    api: AdminApi,
    search_api: SearchApi,
    opensearch: OpenSearchProbe,
    compose_control: ComposeControl,
    registered_source: SourceDirectory,
    search_probe_document: SearchProbeDocument,
) -> None:
    """【何を確認するか】(AIT-92)
    OpenSearch が止まっている間、OpenSearch を読む EP-01・02・09・10・11・12 と、OpenSearch へ中継する
    EP-15 が 503 `unavailable`(`retryable=true`。EP-15 の `message` は固定文でパスを載せない)になり、設定だけの EP-14 と `/healthz` は 200 のままであること。EP-13 は
    `opensearch` が `abnormal`、`api` が `normal` であること。EP-06 は OpenSearch に依存する Crawler が
    失敗するため 503 になること。OpenSearch を戻した後、4 つのサービスが healthy になり、読み取りと
    クロールが成功すること。

    【前提と手順】
    前提: 登録済みのソース S(md 1 件をクロール済み)。
    手順:
      1. OpenSearch を止める(`stopped`)。
      2. EP-01・02・09・10・11・12・15 と EP-13・14・`/healthz` を呼ぶ。EP-15 は一意なパス(`/{一意}/_search`)でも
         呼ぶ。EP-06 を呼ぶ。
      3. OpenSearch を起動し直し(区間を抜ける)、opensearch・indexer・crawler・api の healthy を待つ。
      4. EP-01 が 200 に戻り、EP-13 が `normal` に戻るのを待つ。md を足して EP-06 でクロールする。

    【期待する結果とその根拠】
    - 手順 2: EP-01・02・09・10・11・12・15 は 503 `unavailable`・`retryable=true`(B 2.2・10.2・7.2)。
      EP-15 の `message` に、送った一意なパスの文字列は含まれない(固定文。7.2)。EP-13 は
      `opensearch` が `abnormal`(`reason` は `connection_refused` か `name_not_resolved`)、`api`・`web` が
      `normal`(`crawler`・`indexer` の見え方は記録する。B 10.2 は「他は通常」)。EP-14・`/healthz` は 200。
      EP-06 は 503 `crawler_unavailable`(Crawler が Store 層の障害を返した)か `crawler_unreachable`
      (B 10.2。どちらかを記録する)で `retryable=true`。
    - 手順 4: EP-13 の 4 つが `normal`。EP-01 が 200、EP-15(`GET /`)が 200 で本文の `status` も 200 に戻る。
      クロールは `succeeded` で、文書が 2 件になる(停止前の
      データが残り、再起動後の OpenSearch へ Indexer が書けた)。

    【単体テストでは確認できず実機で確認する点】
    実 OpenSearch の停止で api が受ける接続の失敗の分類(EP-13 の `reason`、503 `unavailable`)、
    OpenSearch に依存する Crawler・Indexer の失敗と、再起動後の復旧(api・Crawler・Indexer の再接続)。

    【Search API の確認】(search-api-architecture 13.3 の障害系。Admin の期待値は変えない)
    停止の前に書いた合成文書(`search_probe_document`)を使う。停止中(手順 2 の中)は、Search の 3 エンド
    ポイント(SEP-01・02・03)がすべて 503 `unavailable`・`retryable=true`。復旧後(手順 4)は、Search の
    3 エンドポイントが正常に応答する(SEP-01 は 200 でその文書 1 件、SEP-02 は 200 で本文、SEP-03 は 200。
    再起動後の OpenSearch に合成文書が残っている)。
    """
    stored = registered_source
    stored.write("first.md", b"# first\n\ntext of first\n")
    first_crawl = run_crawl(api, opensearch, stored.source_id)
    wait_for_source_row(
        api,
        stored.source_id,
        lambda row: row["document_count"] == 1,
        what="EP-01 counting the first document",
    )

    with compose_control.stopped("opensearch"):
        # 2. OpenSearch を読む EP は 503
        reads = {
            "EP-01": api.list_sources(),
            "EP-02": api.get_source(stored.source_id),
            "EP-09": api.list_jobs(source_id=stored.source_id),
            "EP-10": api.get_job(first_crawl["job_id"]),
            "EP-11": api.list_documents(stored.source_id, tab="extract_failed"),
            "EP-12": api.opensearch_cluster(),
            "EP-15": api.opensearch_request({"method": "GET", "path": "/"}),
        }
        for response in reads.values():
            expect_error(response, 503, "unavailable", expected_retryable=True)
        # 503 の `message` は固定文で、送ったパスを載せない(admin-api 7.2・A 5.2)
        unique_index_name = unique_id("ait92-path")
        relay_error = expect_error(
            api.opensearch_request({"method": "GET", "path": f"/{unique_index_name}/_search"}),
            503,
            "unavailable",
            expected_retryable=True,
        )
        assert unique_index_name not in relay_error["message"], (
            f"the 503 message must not carry the path: {relay_error}"
        )
        observed("AIT-92 EP-15 error message", relay_error["message"])
        assert_search_api_unavailable(search_api, search_probe_document)

        states = fetch_component_states(api)
        reason = assert_component_down(states, "opensearch")
        observed("AIT-92 EP-13 opensearch reason", reason)
        observed(
            "AIT-92 EP-13 crawler / indexer",
            {
                name: (states[name]["state"], states[name]["reason"])
                for name in ("crawler", "indexer")
            },
        )
        assert_components_normal(states, ("api", "web"))
        assert_optional_components_not_configured(states)
        meta = expect_json(api.meta(), 200)
        assert meta["cron_timezone"] == "Asia/Tokyo", f"EP-14 needs no other component: {meta}"
        assert expect_json(api.healthz(), 200) == {"status": "ok"}

        crawl_error = expect_json(api.start_crawl(stored.source_id), 503)["error"]
        observed("AIT-92 EP-06 error code", crawl_error["code"])
        assert crawl_error["code"] in {"crawler_unavailable", "crawler_unreachable"}, (
            f"EP-06 must fail as a Crawler failure: {crawl_error}"
        )
        assert crawl_error["retryable"] is True, f"EP-06 must be retryable: {crawl_error}"

    # 3. 復旧(`stopped` が 4 つのサービスの healthy を待つ)。4. 読み取りが 200 に戻る
    poll_until(
        api.list_sources,
        lambda response: response.status_code == 200,
        timeout_secs=COMPONENT_RECOVERY_TIMEOUT_SECONDS,
        poll_interval_secs=COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
        what="EP-01 answering 200 again",
    )
    wait_for_components_normal(api, ("crawler", "indexer", "opensearch", "api"))
    expect_json(api.list_sources(), 200)
    relayed = expect_json(api.opensearch_request({"method": "GET", "path": "/"}), 200)
    assert relayed["status"] == 200, f"EP-15 must work again after the recovery: {relayed}"
    poll_until(
        search_api.list_sources,
        lambda response: response.status_code == 200,
        timeout_secs=COMPONENT_RECOVERY_TIMEOUT_SECONDS,
        poll_interval_secs=COMPONENT_RECOVERY_POLL_INTERVAL_SECONDS,
        what="SEP-03 answering 200 again",
    )
    assert_search_api_works(search_api, search_probe_document)

    stored.write("second.md", b"# second\n\ntext of second\n")
    run_crawl(api, opensearch, stored.source_id)
    wait_for_source_detail(
        api,
        stored.source_id,
        lambda body: body["index"]["document_count"] == 2,
        what="EP-02 counting both documents after the recovery",
    )


def test_web_down_marks_only_the_web_component_abnormal_and_recovers(
    api: AdminApi,
    compose_control: ComposeControl,
) -> None:
    """【何を確認するか】(AIT-93)
    `web` が止まっている間、EP-13 の `web` だけが `abnormal` になり、他のコンポーネントは `normal`、
    api の読み取り(EP-01・09・12・14 と `/healthz`)は影響を受けず 200 であること。`web` を戻した後、
    EP-13 の `web` が `normal` に戻ること。

    【前提と手順】
    前提: スクリプトが 5 サービスの healthy を待った後。実 `web` が起動していて、api が
    `http://web:80/admin/` の 200 で `normal` と判定している。
    手順:
      1. `web` を止める(`stopped`)。
      2. EP-13 を読む。EP-01・09・12・14 と `/healthz` を呼ぶ。
      3. `web` を起動し直し(区間を抜ける)、healthy を待つ。
      4. EP-13 を読む(`web` が `normal` に戻るのを待つ)。

    【期待する結果とその根拠】
    - 手順 2: EP-13 は `web` が `abnormal`(`reason` は `connection_refused` か `name_not_resolved`。
      B 8.1)、`crawler`・`indexer`・`opensearch`・`api` が `normal`、任意の 3 つが `not_configured`。
      `web` は api の確認の対象でしかなく、api は `web` に依存しない(compose は api が `web` を待たない)
      ので、EP-01・09・12・14 は 200、`/healthz` は 200 `{"status": "ok"}`。
    - 手順 4: EP-13 の 5 つ(`crawler`・`indexer`・`opensearch`・`api`・`web`)が `normal`。

    【単体テストでは確認できず実機で確認する点】
    実 `web` の停止で、api が `http://web:80/admin/` への接続で受ける失敗の分類(EP-13 の `reason`。
    Docker が停止したコンテナの名前を解決できなくなるか、接続が拒否されるかは環境による)、
    `web` の再起動後に api が再び `normal` と判定すること。
    """
    with compose_control.stopped("web"):
        states = fetch_component_states(api)
        reason = assert_component_down(states, "web")
        observed("AIT-93 EP-13 web reason", reason)
        assert_components_normal(states, ("crawler", "indexer", "opensearch", "api"))
        assert_optional_components_not_configured(states)

        reads = {
            "EP-01": api.list_sources(),
            "EP-09": api.list_jobs(),
            "EP-12": api.opensearch_cluster(),
            "EP-14": api.meta(),
        }
        for response in reads.values():
            expect_json(response, 200)  # 失敗時のメッセージに、EP のパスが出る
        assert expect_json(api.healthz(), 200) == {"status": "ok"}

    # 3. 復旧(`stopped` が `web` の healthy を待つ)。4. api が `web` を再び normal と判定する
    states = wait_for_components_normal(api, ALL_RUNNING_COMPONENTS)
    assert_optional_components_not_configured(states)
