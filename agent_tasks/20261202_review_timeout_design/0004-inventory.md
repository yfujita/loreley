# 0004 棚卸し(フェーズ 1)

- 日付: 2026-12-05
- 担当: 調査用サブエージェント(読み取りのみ)が作成し、メインエージェントが保存・一部をコードで再確認した
- 比較基準: ブランチ `feature/13-review-timeout-design`(main の HEAD 5f15695)
- 正とした設計書: api-base-design-v0.3、admin-api-v0.4、admin-api-architecture-v0.3、ui-admin-frontend-architecture-v0.4、crawler-api-v0.5、crawler-architecture-v0.5、indexer-architecture-v0.10、system-design-v0.9、crawler-module-structure-v0.6、indexer-module-structure-v0.4(いずれも `docs/v0.x/system-design/` 配下。以下は略記)

## 凡例

- 「一致」: 一致 / 不一致 / 記載なし(設計書に記載なし)/ 未確認
- 「状態」: 仮値(設計書が仮値と明記)/ 承認済み / 導出 / 不明 / 未決
- 行番号は調査時に実際に確認したもの。確認していないものは「未確認」
- テスト専用の値(Playwright・CI・単体テスト内)は対象外

## メインエージェントによる再確認(2026-12-05。コードを直接読んだ)

| 項目 | 結果 |
| --- | --- |
| api の値(T-27・28・32・33・34・36) | `apps/api/src/loreley_api/config.py:93-115` が報告どおり(10.0/2/3.0/60.0/3.0/60.0) |
| nginx(T-13〜15) | `apps/web/nginx/default.conf:76-81` が報告どおり(5s/30s/90s)。コメントは「api は約 63 秒待つ」前提 |
| web(T-16〜19) | `client.ts:13,15`(45_000/90_000)、`queryClient.ts:17-18`(1/1000)が報告どおり |
| M-1 | 事実。`apps/crawler/Dockerfile:112-119` のコメントが `stop_grace_period` を「30 秒以上にする(別タスク)」と書くが、compose は 30 秒を指定済み(T-06) |
| M-11 | 実害なし。`scan.py:96,134` は設定値(`scan_pit_keep_alive_seconds`=60)を使う。`"90s"` はテスト側の入力値とみられる(テストの意図は未確認) |
| M-12 | **事実**。Indexer の通常クライアントは `retry_on_timeout=True` が既定(`connection.py:85`)で、`delete_by_query` 用だけ `retry_on_timeout=False`・`retry_on_status=()`(`:72`)。読み取りタイムアウトも再試行され、最悪 30×3=90 秒。api(読み取りタイムアウトは再試行しない)・Crawler(Retrier 3 回)と方針が異なる |

## 1. 棚卸し表

### 1.1 compose / Dockerfile / Nginx / infra

| ID | 項目 | 値 | 単位 | 設計書の出典 | コード・設定の場所 | 一致 | 状態 | 関連 U・HO | 連動テスト |
|---|---|---|---|---|---|---|---|---|---|
| T-01 | opensearch healthcheck | interval 10 / timeout 10 / retries 12 / start_period 60(curl `_cluster/health?wait_for_status=yellow&timeout=5s`) | 秒 | system-design 配下に記載なし。deploy/compose/README.md:151,200(3.9.0 の起動 1〜2 分、60+10×12、unhealthy を 1 回観測)。test-results/indexer-integration.md:158(原因は未特定。start_period を 120 にしても 60 に戻しても成功) | deploy/compose/compose.yaml:98-103 | 記載なし | 不明(README の観測記述のみ) | — | なし(IT の compose.test.yaml は opensearch を上書きしていない。未確認) |
| T-02 | indexer イメージ HEALTHCHECK | interval 15 / timeout 5 / retries 3 / start-period 120(コマンド内 timeout 3) | 秒 | crawler-architecture-v0.5:855。indexer-architecture-v0.10 に記載なし | apps/indexer/Dockerfile:96(コメント 86-94)。compose.yaml:166 は継承 | 一致 | 不明 | — | IT の compose.test.yaml は indexer を上書きしない(未確認) |
| T-03 | crawler イメージ HEALTHCHECK | 15 / 5 / 3 / start-period 180 | 秒 | crawler-architecture-v0.5:900。crawler-api-v0.5:563 | apps/crawler/Dockerfile:106(コメント 93-104。30×3+約 3≒93 秒、「仮値、実測ではない」)。compose.yaml:216-217 は継承 | 一致 | 仮値 | CAPI-U-10 | IT の compose.test.yaml(api:55-56、crawler:52-53)は interval 3s、start_period 180s で上書き |
| T-04 | api イメージ HEALTHCHECK | 15 / 5 / 3 / start-period 10 | 秒 | admin-api-architecture-v0.3:849(値の突き合わせは未確認)。api-base-design-v0.3 の行は未確認 | apps/api/Dockerfile:91(コメント 86-90)。compose.yaml:249 は継承。apps/api/README.md:98 | 未確認 | 不明 | — | tests/integration/api/test_01_startup.py:47-50(healthy の確認のみ) |
| T-05 | web イメージ HEALTHCHECK | 15 / 5 / 3 / start-period 10(wget `http://127.0.0.1/admin/`) | 秒 | 未確認(ui-admin-frontend-architecture-v0.4:311 は depends_on api のみ確認) | apps/web/Dockerfile:62。compose.yaml:257-263 | 未確認 | 不明 | — | IT api:75 は interval 3s |
| T-06 | stop_grace_period | indexer 30 / crawler 30 / api・web・opensearch は未指定(compose 既定 10) | 秒 | crawler-module-structure-v0.6:965(CM-U-4)。api-base-design-v0.3:256(api は「既定で足りる(仮)」)。crawler-architecture-v0.5:898-899 | compose.yaml:165(indexer)、215(crawler)。api は 237 付近に指定なし | crawler は一致。api・indexer は設計に値なし | 仮値(api は設計が「仮」と明記) | CM-U-4 | なし。docker stop の実機確認は未実施(deploy/compose/README.md:97-98、crawler README:358) |
| T-07 | depends_on の連鎖 | opensearch(healthy)→ opensearch-init(completed)→ indexer(healthy)→ crawler(healthy)。api は opensearch と init のみ。web は api(healthy) | — | api-base-design-v0.3:347 HO-34。ui-admin-frontend-architecture-v0.4:311 | compose.yaml:152-157、197-206、239-243、257-261 | 一致 | 承認済み(BAPI-P-19) | HO-34 | IT の `up` で通る(値の検証ではない) |
| T-08 | restart | unless-stopped | — | api-base-design-v0.3(8 章) | compose.yaml:86,163,212,247,262 | 一致 | 承認済み | — | — |
| T-09 | ADMITTING_LOCK_GRACE_SECONDS の compose 配線 | 既定 60(crawler 用 181、api 用 237。`.env.example:47` は共通変数 `LORELEY_ADMITTING_LOCK_GRACE_SECONDS=60`) | 秒 | api-base-design-v0.3:145。admin-api-architecture-v0.3:623-627(5.9)。HO-44 | compose.yaml:181,237。.env.example:47 | 一致 | 仮値(AAA-U-6 は運用) | AAA-U-6、HO-44 | tests/test_config.py:98(api の既定値) |
| T-10 | Indexer の skip・oversize の ID 件数上限(参考。時間ではない) | 10000 | 件 | indexer-architecture-v0.10 K39 は未決(1197) | compose.yaml:151,189 | 設計は未決 | 仮値(K39) | K39 | 未確認 |
| T-11 | opensearch-init の curl 総時間 | 30(`--max-time`) | 秒 | 記載なし | infra/opensearch/init-indices.sh:24(使用 42,46,54) | 記載なし | 不明 | — | なし |
| T-12 | Nginx resolver | 127.0.0.11 valid=10s | 秒 | ui-admin-frontend-architecture-v0.4:269 | apps/web/nginx/default.conf:63 | 一致 | 不明 | — | 未確認 |
| T-13 | Nginx proxy_connect_timeout | 5 | 秒 | ui-admin-frontend-architecture-v0.4:272 | default.conf:76 | 一致 | 不明(HO-58 に Nginx 数値の項) | HO-58 | 未確認 |
| T-14 | Nginx proxy_send_timeout | 30 | 秒 | 同:273 | default.conf:77 | 一致 | 不明 | HO-58 | 未確認 |
| T-15 | Nginx proxy_read_timeout | 90(api は 3+60≒63 秒待ちうる) | 秒 | 同:273、529(順序 api≒63 < クライアント 90 ≦ Nginx 90)。api-base-design-v0.3:418(HO-58) | default.conf:81 | 一致 | 導出(63 秒に基づく設計、クライアント 90 秒との整合要件) | HO-58、FARC-U-16 | なし |

Nginx に proxy_next_upstream と keepalive の設定は見当たらない。`client_max_body_size 2m`(default.conf:17)は大きさなので除外。

### 1.2 Web(apps/web/src/admin)

| ID | 項目 | 値 | 単位 | 設計書の出典 | コード | 一致 | 状態 | U・HO | 連動テスト |
|---|---|---|---|---|---|---|---|---|---|
| T-16 | fetch の読み取りタイムアウト(GET・HEAD) | 45 000(本文の読み切りまで含む) | ms | ui-admin-frontend-architecture-v0.4:524 | api/client.ts:13(READ_TIMEOUT_MS) | 一致 | 仮値 | FARC-U-16、BAPI-U-6 | api/client.test.ts:415-416(リテラル固定)、435、449 |
| T-17 | fetch の書き込みタイムアウト(POST 等。EP-15 を含む) | 90 000 | ms | 同:524、527 | client.ts:15(WRITE_TIMEOUT_MS) | 一致 | 仮値 | FARC-U-16 | client.test.ts:416。queries/mutations/sendOpensearchRequest.test.ts:119-120 |
| T-18 | 読み取りの再試行回数 | 1(ネットワーク失敗、retryable な api エラー、invalid_response の 502・503・504 が対象。timeout は再試行しない) | 回 | 同:537-541 | queries/queryClient.ts:17(MAX_READ_RETRIES) | 一致 | 不明 | — | queryClient.test.ts:84-85 ほか shouldRetryRead の各ケース |
| T-19 | 再試行の待ち | 1000 | ms | 同:537-541 | queryClient.ts:18(RETRY_DELAY_MS) | 一致 | 不明 | — | queryClient.test.ts:73-79 |
| T-20 | クエリの既定 | staleTime 0 / gcTime 5 分 / mutation retry 0 / networkMode always。個別: sources 編集用は staleTime Infinity・gcTime 0、meta は staleTime Infinity、sendOpensearchRequest は retry 0・gcTime 0、useFetchLatestJob は retry false・staleTime 0 | ms | 同:537-541 | queryClient.ts:55-61。jobs.ts:73-74。meta.ts:13。sendOpensearchRequest.ts | 一致(個別値は未突合) | 不明 | — | queryClient.test.ts:73-79,84 |
| T-21 | ダッシュボードのポーリング | 30 000(バックグラウンドでは止める) | ms | 同:564 | queries/polling.ts:5。dashboard.ts(refetchIntervalInBackground false) | 一致 | 不明 | — | polling.test.ts:18-19。tests/e2e/admin/dashboard/dashboard.spec.ts:335,339,375 |
| T-22 | ジョブ詳細のポーリング(queued・running のとき) | 10 000 | ms | 同:565 | polling.ts:7,34。JobDetailPage.vue(「自動更新 10 秒ごと」) | 一致 | 不明 | — | polling.test.ts:29 |
| T-23 | 名前フィルタのデバウンス | 250 | ms | 未確認 | features/…/IndexFilter.vue:12(NAME_DEBOUNCE_MS) | 未確認 | 不明 | — | 未確認 |

### 1.3 api(apps/api/src/loreley_api)

| ID | 項目 | 値 | 単位 | 設計書の出典 | コード | 一致 | 状態 | U・HO | 連動テスト |
|---|---|---|---|---|---|---|---|---|---|
| T-24 | uvicorn の停止・keep-alive | timeout_graceful_shutdown 未指定(既定 None)。単一プロセス。timeout_keep_alive も未指定(uvicorn 0.54.0 の既定 5 秒) | 秒 | admin-api-module-structure-v0.2:223,986(AAM-P-28。実装時に決める) | main.py:150(uvicorn.run) | 一致(未指定は設計の既定どおり) | 案(AAM-P-28 は未決) | AAM-P-28 | tests/test_main*(行は未確認) |
| T-25 | anyio の既定スレッドプール | 40(ライブラリ既定。anyio 4.16.0) | 本 | api-base-design-v0.3:83 | コードで明示指定なし(確認範囲では) | 一致 | 承認済み | BAPI-U-6 | — |
| T-26 | 区分別の同時実行上限 | opensearch 16 / crawler 4 / probe 8 / opensearch_request 4(合計 32)。EP-15 は最大約 20 秒スレッドを保持(コメント 25-26)。run_all は abandon_on_cancel=True(74-77) | 本 | admin-api-architecture-v0.3:768-782(8.1)、836-837 | common/concurrency.py:28-33 | 一致 | 仮値 | BAPI-U-6、AAA-U-7 | tests/common/test_concurrency.py:52,145 |
| T-27 | OpenSearch の 1 要請のタイムアウト | 10.0(gt 0、le 120) | 秒 | api-base-design-v0.3:222。admin-api-architecture-v0.3:287-302(3.7)、824 | config.py:93。connection.py | 一致 | 仮値 | BAPI-U-6、AAA-U-7 | tests/test_config.py:79,170,261-298 |
| T-28 | OpenSearch の再試行 | max_retries 2(le 5)。retry_on_status 429・500・502・503・504。retry_on_timeout False。再試行の間に待ちなし(opensearch-py の transport.py:414-454 に sleep なし) | 回 | api-base-design-v0.3:222。admin-api-architecture-v0.3:287-302 | config.py:94。infrastructure/opensearch/connection.py:21,84-95 | 一致 | 仮値 | BAPI-U-6 | test_config.py:114,265,288-290。infrastructure/opensearch/test_connection.py:74,88 |
| T-29 | OpenSearch のプールとプローブ用クライアント | 読み取り pool_maxsize 16 / プローブ 8。プローブ用は max_retries 0・retry_on_status ()。タイムアウトは health_probe 系(3) | 本・回 | admin-api-architecture-v0.3:287-302,799(8.4) | connection.py:23-24 | 一致 | 仮値 | AAA-U-7 | infrastructure/opensearch/test_connection.py:74(16)、88(8) |
| T-30 | EP-15 の中継 | Timeout(connect=10, read=10)、retries=False、プール 16、応答上限 1 MiB | 秒・本 | admin-api-architecture-v0.3:304-334(3.8)、admin-api-v0.4:993 | infrastructure/opensearch/request_relay.py:45,48,61-62 | 一致(1 MiB と 16 の突合は未確認) | 仮値 | BAPI-U-6、AAA-U-7 | tests/test_config.py の該当は未確認 |
| T-31 | EP-15 の応答全体の期限 | なし(読み取りタイムアウトは 1 回の recv ごと) | — | admin-api-architecture-v0.3:976(AAA-U-7。未決) | 実装に期限なし | 一致 | 未決 | AAA-U-7 | なし |
| T-32 | api→Crawler の接続タイムアウト | 3.0(le 60) | 秒 | api-base-design-v0.3:223,302。admin-api-architecture-v0.3:339-352(4.1)、823 | config.py:105。infrastructure/crawler_client/http_client.py:51-52 | 一致 | 仮値 | CAPI-U-10、BAPI-U-6、HO-9(U-10) | test_config.py:79-98,122,291-292 |
| T-33 | api→Crawler の応答タイムアウト | 60.0(le 600)。自動再送なし(retries=False)、Connection: close、プール 4 | 秒 | api-base-design-v0.3:223,226。admin-api-v0.4:1137(9.1) | config.py:106。http_client.py:44,51-52 | 一致 | 仮値 | CAPI-U-10、BAPI-U-6、AAA-U-7 | test_config.py:123,292-294 |
| T-34 | ヘルスプローブのタイムアウトとプール | 3.0(le 30)。http_probe は Timeout(total=3)、num_pools 4、プール 8、retries=False | 秒 | api-base-design-v0.3:224。admin-api-architecture-v0.3:665(6.1)、825 | config.py:107。infrastructure/probes/http_probe.py:28,33-34 | 一致 | 仮値 | AAA-U-10 | test_config.py:124,295-296,322 |
| T-35 | EP-13(ダッシュボード)の全体期限 | probe_timeout + 1 = 4(DEADLINE_MARGIN_SECONDS = 1.0)。期限後は放棄。web の確認は `{web_url}/admin/` | 秒 | api-base-design-v0.3:224。admin-api-v0.4:1073-1080。HO-55(415) | admin/services/dashboard.py:37,70,35 | 一致(web の確認方法は設計書内で不一致。M-2) | 仮値 | AAA-U-10、HO-55 | tests/admin/services/test_dashboard.py:254,383,427 |
| T-36 | just_acquired の猶予(api 側) | 60.0(gt 0、le 3600) | 秒 | api-base-design-v0.3:145。admin-api-architecture-v0.3:623-627,835 | config.py:115。compose.yaml:237 | 一致 | 仮値 | AAA-U-6、HO-44 | test_config.py:98,159,183,264,297-298。tests/api_config.py:25 |
| T-37 | EP-13 の期限後に残るスレッド | 最大約 3 秒(HTTP)、約 6 秒(opensearch の再試行を含む)。トークンは放棄時に返る | 秒 | admin-api-architecture-v0.3:665(6.1)。admin-api-module-structure-v0.2:150(AAM-P-27) | 導出値(コードに独立した定数なし) | — | 導出(名前解決が Timeout の対象外という推測は未確認) | AAA-U-10 | なし |

### 1.4 crawler(apps/crawler/src/loreley_crawler)

| ID | 項目 | 値 | 単位 | 設計書の出典 | コード | 一致 | 状態 | U・HO | 連動テスト |
|---|---|---|---|---|---|---|---|---|---|
| T-38 | 停止の時間予算 | uvicorn graceful 10 / Scheduler join 5 / Runner join 5。最悪約 20、Store 層の再試行が加わると最大約 90(Dockerfile のコメント) | 秒 | crawler-architecture-v0.5:898-899。crawler-module-structure-v0.6:965(CM-U-4)。crawler README:248 | main.py:88(STOP_JOIN_TIMEOUT_SECONDS 5.0)、91(HTTP_GRACEFUL_SHUTDOWN_SECONDS 10)、315 | 一致(値)。Dockerfile コメントは古い(M-1。再確認済み) | 仮値 | CM-U-4 | tests/main/test_real_server.py:143 |
| T-39 | ハートビート | lease 300 / interval 100 / retry interval 10 / stop timeout 30(request timeout の 2 倍以上) | 秒 | crawler-architecture-v0.5:487,912-952(11 章)。system-design-v0.9:873 | config.py:304-310,173(HEARTBEAT_STOP_TIMEOUT_FACTOR 2),189-208(check_heartbeat_timing)。jobs/locks/heartbeat.py:50-53 | 一致 | 仮値 | CM-U-6、CA-U-1 | tests/test_config_loading.py:88-95,536,631,635。tests/jobs/locks/test_heartbeat.py:54-57 |
| T-40 | Store 層・ハートビート用 OpenSearch クライアント | store 30.0 / heartbeat 10.0(config.py:259-264)。クライアント側は max_retries 0、retry_on_timeout False、retry_on_status () | 秒 | crawler-architecture-v0.5:912-952(11 章) | config.py:259-264。infrastructure/opensearch/connection.py:22-24,92-94 | 一致 | 仮値 | CM-U-6 | tests/infrastructure/opensearch/test_connection.py:18,26。tests/test_config_loading.py:149,377,743 |
| T-41 | 共通 Retrier | max_attempts 3 / 初期 1.0 / 倍率 2.0 / 上限 30.0 / jitter 0.2(短くする方向のみ)。待ちは 1.0 秒単位で分割 | 回・秒 | system-design-v0.9:467-468。crawler-architecture-v0.5:563-573(6.1) | config.py:297-301。common/retry.py:22,52-62 | 一致 | 仮値 | — | tests/test_config_loading.py:96-101,177,382,721 |
| T-42 | 全件走査・削除の設定 | scan_page_size 1000 / PIT keep_alive 60 / scan 要請タイムアウト 60.0 / bulk_delete_batch 1000 | 件・秒 | crawler-architecture-v0.5 の 11 章(値の案)。crawler-module-structure-v0.6:967(CM-U-6) | config.py:269-272。infrastructure/opensearch/settings.py:20-23 | 一致(要請タイムアウトは設計が空欄。M-5) | 仮値 | CM-U-6、CA-U-18 | tests/infrastructure/opensearch/test_settings.py:10-12。test_request_shape.py:199,218,223("90s" を検証。M-11。再確認: 実害なし) |
| T-43 | Indexer API 別のタイムアウト | start 30 / finish 30 / status 30 / last_seen 60 / register_batch 300 / discard_deletions 600 / delete_documents 4200 / delete_deletion_records 60 | 秒 | crawler-architecture-v0.5:912-952(11 章)。crawler-api-v0.5(未確認の行) | config.py:276-284。infrastructure/indexer_client/config.py:16-23 | 一致(11 章の仮値) | 仮値 | CM-U-6、API-U-5・API-U-6 | tests/test_config_loading.py:133-135。tests/infrastructure/indexer_client/test_failures.py:161,168-176 |
| T-44 | Indexer クライアントの接続 | connect_timeout 10.0。num_pools 1。Timeout(connect, read)、retries=False(再試行は Retrier に委ねる) | 秒 | 11 章に値なし | infrastructure/indexer_client/config.py:41。http_client.py:74,236-239 | 記載なし(M-5) | 不明 | — | test_failures.py:161 |
| T-45 | 終了確認のポーリング | interval 5.0 / timeout 1800.0 / 連続失敗上限 3 | 秒・回 | crawler-architecture-v0.5:707-712(7.6) | config.py:322-324。crawl/settings.py:33-35 | 一致 | 仮値 | crawler README:344(妥当性は「未確認」) | tests/test_config_loading.py:107。tests/crawl/test_finish_notice.py:112-114 |
| T-46 | Job Runner の走査間隔 | 5.0 | 秒 | crawler-architecture-v0.5(11 章) | config.py:304。jobs/settings.py:28 | 一致 | 仮値 | CM-U-6 | tests/jobs/test_settings.py:13。test_config_loading.py:110-113 |
| T-47 | just_acquired の猶予(crawler 側) | 60.0 | 秒 | crawler-api-v0.5:375,386。api-base-design-v0.3:145 | config.py:305。jobs/settings.py:29。compose.yaml:181 | 一致 | 仮値 | AAA-U-6、HO-44 | tests/test_config_loading.py:110-113 |
| T-48 | Scheduler の判定周期 | 30.0 | 秒 | crawler-architecture-v0.5(11 章)。CM-U-6 | config.py:310。scheduler/settings.py:17 | 一致 | 仮値 | CM-U-6 | tests/scheduler/test_scheduler.py:698。test_config_loading.py:114 |
| T-49 | 競合の読み直し・書き込み再試行の回数 | jobs の競合の読み直し 3(common/conflict.py:9)、sources 5(sources/source_store.py:63)、job 記録の書き込み 3(jobs/records/document_records.py:23) | 回 | crawler-api-v0.5:656(CAPI-U-10 は jobs 3、sources 5 に言及)。11 章の表に載っていない(M-6) | 左記 | 一部のみ記載(document_records の 3 は設計に未確認) | 仮値(CAPI-U-10) | CAPI-U-10 | 未確認 |
| T-50 | 文書ごとの再送 | 同じバックオフを使い、文書ごとに 3 回(別カウント) | 回 | 未確認 | crawl/indexer_calls.py(wait_before_resend。行は未確認) | 未確認 | 不明 | — | 未確認 |
| T-51 | 起動時の回復中に api から見える不通 | 1 操作あたり約 93 秒(30×3+約 3)×2 操作程度 → 約 3 分(導出)。この間は接続拒否に見える | 秒 | admin-api-architecture-v0.3:410-412(4.7)。admin-api-v0.4:1138。crawler README:237。crawler-api-v0.5:134。api-base-design-v0.3:368(HO-45) | 導出値(T-03、T-40、T-41) | — | 導出(実機未確認。compose.yaml:13、deploy/compose/README.md:117) | HO-45 | crawler IT の CIT-01(回復後の healthy。時間の検証ではない) |

### 1.5 indexer(apps/indexer/src/loreley_indexer)

| ID | 項目 | 値 | 単位 | 設計書の出典 | コード | 一致 | 状態 | U・HO | 連動テスト |
|---|---|---|---|---|---|---|---|---|---|
| T-52 | OpenSearch の要請タイムアウトと transport の再試行 | os_request_timeout 30.0(le 300)、os_transport_max_retries 2(le 5) | 秒・回 | indexer-architecture-v0.10:255 は再試行 3 回・1 秒の 2 倍・上限 30 秒・jitter を案として記載するのみ。値は README 3 章に委ねる(896-913 の 15.7、K39) | config.py:61-62 | 記載なし(M-3) | 仮値(README:69「設計書で未決のため仮値」) | K39 | tests/test_config.py:36-37,129-131,204-205 |
| T-53 | transport の retry_on_status・retry_on_timeout | 通常クライアント: retry_on_status DEFAULT_RETRY_ON_STATUS = 502・503・504、**retry_on_timeout True(再確認済み)** → 読み取りタイムアウトも再試行され最悪 30×3=90 秒。delete_by_query 用: retry_on_timeout False・retry_on_status ()(ただし接続エラーは最大 2 回再試行) | — | 設計に記載なし | infrastructure/opensearch/connection.py:20,37-39,63-72,82-99 | 記載なし(M-3、M-12) | 不明 | K39 | 未確認 |
| T-54 | delete_by_query のタイムアウト | 600.0(le 3600)。専用クライアント | 秒 | indexer-module-structure-v0.4:228(専用クライアントに言及) | config.py:64-66。connection.py:16 | 記載なし(値) | 仮値 | K39 | tests/test_config.py:38,131 |
| T-55 | 競合・バックオフ | write_conflict_max_rereads 3 / update_retry_on_conflict 3 / delete_by_query_max_reruns 5 / backoff 初期 1.0・倍率 2.0・上限 30.0 | 回・秒 | K39(未決)。indexer-architecture-v0.10:255 | config.py:82-87 | 記載なし | 仮値 | K39、U-31(4) | tests/test_config.py:48-53,109-111,132-134 |
| T-56 | 削除ワーカー | deletion_poll_interval 2.0 / backoff 上限 300.0 / delete_error_retry_attempts 3 / discard_max_attempts 20 | 秒・回 | K39(未決) | config.py:95-98。crawl_runs/deletion/executor.py:51-53(jitter 0.5〜1.0 倍) | 記載なし | 仮値 | K39 | tests/test_config.py:59-62,117-120。IT の compose.test.yaml で 1〜5 に上書き(1.6) |
| T-57 | 要約(compose では summary_enabled false) | summary_rescan_min 60.0 / max 3600.0 / llm_timeout 60.0 / summary_max_attempts 3 | 秒・回 | K39、U-9(未決) | config.py:101-109 | 記載なし | 仮値 | U-9、K39 | tests/test_config.py:65-70,122-127 |
| T-58 | 停止 | 削除ワーカー join 10.0・要約ワーカー join 10.0。uvicorn は timeout_graceful_shutdown 未指定 | 秒 | indexer-module-structure-v0.4:453,509(M-18。各 10 秒、コードの固定値)。admin-api-module-structure-v0.2:223,986 | crawl_runs/deletion/worker.py:30。documents/summarization/worker.py:19。main.py:238 | 一致 | 承認済み(M-18。10 秒は固定値) | CM-U-4 | tests/test_main.py(行は未確認) |

### 1.6 IT 用の上書き(位置のみ。実運用値との関係のため)

- tests/integration/api/compose.test.yaml: 32(indexer の DELETION_POLL_INTERVAL 5)、46(crawler の POLLING_INTERVAL 10)、49(POLLING_TIMEOUT 120)、51(RUNNER_SCAN_INTERVAL 1)、55-56・66・75(healthcheck interval 3s。crawler は start_period 180s)
- tests/integration/crawler/compose.test.yaml: 25(DELETION_POLL_INTERVAL 1)、42(POLLING_INTERVAL 2)、45(POLLING_TIMEOUT 120)、47(RUNNER_SCAN_INTERVAL 1)、52-53
- tests/integration/indexer/compose.test.yaml: 23(DELETION_POLL_INTERVAL 1)
- IT のテスト側の待ち(tests/integration/api/support.py:76-104、indexer/support.py:54,262)はテスト専用で対象外

## 2. 不一致・設計のみ・コードのみ

| ID | 種別 | 内容 | 場所 |
|---|---|---|---|
| M-1 | 不一致(コメントが古い。再確認済み) | Crawler の Dockerfile が `stop_grace_period` 30 秒以上を「別タスク」と書くが、compose は 30 秒を指定済み | apps/crawler/Dockerfile:112-119 と deploy/compose/compose.yaml:215 |
| M-2 | 不一致(設計書内・設計とコード) | EP-13 の `web` の判定は、admin-api-v0.4:1076 と admin-api-architecture-v0.3:704(6.3)では WEB_DIST_DIR のまま。HO-55(api-base-design-v0.3:415)とコードは `{web_url}/admin/`。admin-api-module-structure-v0.2:357 には WebDistProbe.check(directory) が残る。コードに WebDistProbe が残るかは未確認 | apps/api/src/loreley_api/admin/services/dashboard.py:9,33-35 |
| M-3 | 設計に値なし(コードのみ) | Indexer の OpenSearch 要請タイムアウト 30 秒・transport 再試行 2 回・retry_on_status・delete_by_query 600 秒などは indexer-architecture-v0.10 に値がない(README 3 章と K39 の未決のみ) | T-52〜T-57 |
| M-4 | 設計に値なし(コードのみ) | opensearch の healthcheck(T-01)、init の curl 30 秒(T-11)は system-design 配下に記載なし(README の観測記述のみ) | compose.yaml:98-103。init-indices.sh:24 |
| M-5 | 設計が空欄または記載なし | Crawler の接続タイムアウト 10 秒、Indexer クライアントの connect 10 秒は 11 章に値なし。scan 要請タイムアウト 60 秒は設計が空欄 | T-42、T-44 |
| M-6 | 設計の記述が限定的 | 競合の読み直し 3・5 回(CAPI-U-10 が言及)と job 記録の書き込み 3 回は 11 章の表に載っていない | T-49 |
| M-7 | 設計のみ(コードに独立した定数なし) | EP-13 の期限後の残スレッド時間(約 3・6 秒)は設計の導出値のみ | T-37 |
| M-8 | 設計のみ(未実装) | EP-15 の応答全体の期限(AAA-U-7。未決) | T-31 |
| M-9 | 設計のみ(未検証) | `docker stop` と起動中の見え方は設計・README とも「実機未確認・未実施」 | compose.yaml:13。deploy/compose/README.md:97-98,117。crawler README:358 |
| M-10 | コードのみ | Web の名前デバウンス 250ms は設計の対応行が未確認 | T-23 |
| M-11 | 食い違い(再確認: 実害なし) | PIT 保持時間の既定は 60 だが、test_request_shape.py は "90s" を検証。コードは設定値を使う(scan.py:96,134)ので、テスト入力値とみられる | T-42 |
| M-12 | 食い違い(再確認: 事実) | Indexer 通常クライアントの retry_on_timeout が True(connection.py:85)。api は再試行しない・Crawler の Store 層は max_retries 0 で Retrier 3 回。opensearch-py の既定は False なので、明示指定が既定を上書きしている | T-53 |

## 3. 突き合わせ

### (a) 0000 の As-Is 表 6 項目

- Admin API→Crawler: T-32、T-33
- Admin API→OpenSearch: T-27、T-28、T-29、T-30
- /healthz(ダッシュボードの死活確認): T-04、T-34、T-35
- Web UI→Admin API: T-16〜T-22、T-15
- just_acquired の猶予: T-36、T-47、T-09
- 同時実行の上限: T-26、T-25

### (b) U・HO 項目

- CAPI-U-10(crawler-api-v0.5:656): api→Crawler の HTTP タイムアウトと更新・解放の競合の再試行回数が仮値で未決。対応 T-32、T-33、T-49
- BAPI-U-6(api-base-design-v0.3:589): 区分別の上限(16・4・8・4。仮値)と Crawler・OpenSearch のタイムアウトの実測。対応 T-26、T-27、T-28、T-32、T-33
- AAA-U-6(admin-api-architecture-v0.3:975): just_acquired の猶予が Crawler の設定とずれたときの運用。対応 T-09、T-36、T-47
- AAA-U-7(同:976): 同時実行の上限、Crawler の待ちの長さの上限、R-3・R-6・EP-02 の所要時間、stalled の確認読みの頻度、O1 の応答の大きさ(AAPI-U-5、CAPI-U-10)、EP-15 の応答全体の期限の要否。対応 T-26、T-31、T-33
- AAA-U-10(同:979): EP-13 の期限後に残るスレッドの数と時間(名前解決が urllib3 の Timeout の対象外という推測の確認を含む)。対応 T-35、T-37
- AAPI-U-5(admin-api-v0.4:1389): EP-01 の件数集計と EP-09 の stalled 導出の負荷の実測。対応する値は台帳にない(EP ごとの OpenSearch 呼び出し回数と関係。未確認)
- FARC-U-16(ui-admin-frontend-architecture-v0.4:1191): クライアント 45 秒・90 秒の実測(BAPI-U-6)。Nginx の proxy_read_timeout との整合要件が加わった。対応 T-16、T-17、T-15
- HO-9 の U-10 部分(api-base-design-v0.3:302): Crawler 3 秒・60 秒は仮値で、実測は BAPI-U-6 と AAA-U-7。対応 T-32、T-33
- HO-47(同:375)・HO-48(同:376): タイムアウト関連の子項目は FARC-U-16、FARC-U-21・22(Nginx 越しの `%2F` と API クライアントの設定の実機確認。T-13〜T-15)、AAA-U-7・10。**HO-47・48 の全文の子項目のうち上記以外は未読**(A10 のとおり、タイムアウト関連以外は本タスクで閉じない)
- HO-58(同:418): Nginx の数値。対応 T-12〜T-15。HO-45(同:368): 起動時の見え方。対応 T-51

### (c) grep のうち表に載せなかった行

- パターン: `timeout|retry|retries|grace|interval|start.?period|lease|heartbeat|deadline|backoff|limit|pool|stop_grace`(大文字小文字を区別しない `-rniE`)
- 対象 1: apps(tests と node_modules を除く)。1571 行(api 260、crawler 619、indexer 230、web 462)
- 対象 2: deploy と tests/integration/*/compose.test.yaml。53 行
- 結果ファイル: スクラッチパッドの `grep_apps.txt`
- 不採用の理由:
  - ロック文書・導出で使う語としての `lease`(lease_expires_at の読み取り・表示)は時間値の定義ではない。例: crawler の jobs/locks/lock_document.py・lock_store.py、indexer の common/locks.py、api の admin/derivation/lock_state.py・admin/services/stalled_check.py
  - 型・分類名としての `retry`(retryable フラグ、エラー分類、UI の再試行ボタン)。例: crawler の connectors/interface/errors.py、web の再試行ボタン
  - Retrier の呼び出し側(jobs/records/purge.py:27,100-101,105,118-119 など)は値が T-41 で一括管理
  - 件数・サイズの `limit`(ページ取得、取り込み件数上限、ID 件数上限)は時間と無関係。例: crawler の connectors/filesystem/fetch.py:127-131、crawl/run.py:88,243,432、indexer の crawl_runs/lifecycle/records.py:62、registration.py:154-155
  - `retry_after_conflict` の呼び出し(indexer の crawl_runs/lifecycle/restart.py:17,61、start.py:35,85,106)は値が T-55 の設定を参照するだけ
  - `pool` のうち接続プール以外(スレッドプール名など)。接続プールの値は T-26、T-29、T-30、T-33、T-34、T-44 に含めた
  - web の生成コード、openapi の JSON、README の記述は設計との重複または対象外
  - 大きいファイルの定義・既定値以外の行(検証メッセージ、doc コメント)
- **照合の限界(正直な記録)**: 1571 行を 1 行ずつ分類したわけではない。ファイルごとの件数と抜粋の確認まで。分類別の件数は未集計。web の 462 行は src の概観のみ。除外ディレクトリの完全な一覧は再確認できていない。C1 の「漏れがないこと」は、フェーズ 2 以降で値を使うたびに追加確認する前提とする

## 4. 整合性に関わる事実(判断はしない。フェーズ 2 の入力)

- F-1: Web の読み取り 45 秒(T-16)、書き込み 90 秒(T-17)。再試行は 1 回・待ち 1 秒(T-18、T-19)で timeout は再試行しない。Nginx の proxy_read_timeout は 90 秒(T-15)で書き込み 90 秒と同値。設計は「api≒63 秒 < クライアント 90 秒 ≦ Nginx 90 秒」(ui-admin-frontend-architecture-v0.4:529)
- F-2: api→Crawler は接続 3 秒と応答 60 秒で最大約 63 秒(T-32、T-33)。Nginx のコメントも同前提(default.conf:78-80)。どの EP が Crawler を呼ぶかは未確認
- F-3: api→OpenSearch は 1 要請 10 秒、再試行 2 回、再試行の間に待ちなし(T-27、T-28)。1 回の呼び出しは最大 30 秒になりうる。EP ごとの直列の読み取り回数と Web 読み取り 45 秒(T-16)の関係は、設計が「実測で確認」とする
- F-4: Crawler の Store 層は 30 秒×3 で約 90 秒(T-40、T-41)。api→Crawler の応答 60 秒(T-33)を超える。api-base-design-v0.3:226 が実測後に見直すと記載(CAPI-U-10、BAPI-U-6)
- F-5: ハートビートは retry 10 < interval 100 < lease 300、stop 30 ≧ heartbeat 要請 10×2(T-39、T-40)。check_heartbeat_timing(config.py:189-208)が検査する。再試行間隔 10 秒と要請タイムアウト 10 秒が同値
- F-6: 停止予算は Crawler が 10+5+5(T-38)で compose 30(T-06)。Indexer は uvicorn に graceful 指定なしでワーカー 10 秒×2(T-58)。api は uvicorn に graceful 指定なしで compose 既定 10(T-24、T-06)
- F-7: Crawler の起動時の回復は約 93 秒を複数回で約 3 分になりうる(T-51)。start-period 180(T-03)。api と web は crawler を待たない(T-07)。api→Crawler の接続は 3 秒で、回復中は接続拒否として即時に見える
- F-8: Indexer API のタイムアウト(T-43)は register_batch 300、discard 600、delete_documents 4200。Indexer 側の OpenSearch は 30 秒×最大 3 回(T-52)、delete_by_query は 600 秒(T-54)。ポーリング上限は 1800 秒(T-45)
- F-9: 読み取りタイムアウトの再試行方針が揃っていない。api は再試行しない(T-28)、Crawler の Store は max_retries 0 で Retrier が 3 回(T-40、T-41)、Indexer の通常クライアントは retry_on_timeout True(T-53。M-12 再確認済み)。retry_on_status も api は 5 種、Indexer は 502・503・504
- F-10: 猶予 60 秒は api と Crawler が別の環境変数名で、compose が共通変数(`.env.example:47`)から配る(T-09)。ハートビートの lease は 300 秒(T-39)
- F-11: EP-13 の期限は 4 秒(T-35)で、ダッシュボードのポーリング間隔 30 秒(T-21)の内側。期限後の残スレッドは最大約 3〜6 秒(T-37)
- F-12: opensearch の healthcheck は start_period 60 秒+10 秒×12 回(T-01)。indexer の start-period は 120、crawler は 180(T-02、T-03)。OpenSearch 3.9.0 の起動は 1〜2 分で、unhealthy を 1 回観測(README:151,200)
- F-13: PIT keep_alive は既定 60(T-42)。テストの "90s" は入力値とみられる(M-11)

## 5. 未確認事項(フェーズ 2 以降で扱う)

- opensearch の healthcheck、init の curl、Indexer の OpenSearch 値の設計上の根拠(M-3、M-4)
- api・web の HEALTHCHECK の値と設計書の突き合わせ(T-04、T-05)、api-base-design-v0.3:222-226 の各値の状態語の個別確認
- Nginx 値と compose の値を直接検証するテストは見つからなかった(T-01〜T-15)
- M-2 の WebDistProbe の有無
- **どの EP が Crawler を呼ぶか、EP ごとの OpenSearch の直列呼び出し回数**(F-2、F-3、AAPI-U-5 の前提。フェーズ 2 の K1・K2 で必須。admin-api-architecture-v0.3 と実装を読んで確定する)
- Indexer の crawl_runs/deletion/worker.py と main の停止テストの行番号、api の tests/test_main* の行番号
- crawl/indexer_calls.py の行番号と設計上の根拠(T-50)、Web の IndexFilter の設計上の根拠(T-23)
- `docker stop` 時の実際の停止時間、起動中の見え方(M-9。フェーズ 4 で測る)
- HO-47・48 の全文の子項目のうち、上で触れていないもの
- Web の Vite 開発プロキシなど本番経路以外のタイムアウトは見ていない

## 6. 次のアクション

- フェーズ 2(計算による整合確認)へ進む。入力は F-1〜F-13 と M-1〜M-12、および「どの EP が Crawler を呼ぶか・EP ごとの OpenSearch 読み取り回数」の確定
- M-1(Dockerfile のコメント)と M-12(Indexer の retry_on_timeout 方針)は整合確認表に載せる。M-12 は方針変更(ロジック)に当たる可能性があるので、判断はフェーズ 2・5 で行う
