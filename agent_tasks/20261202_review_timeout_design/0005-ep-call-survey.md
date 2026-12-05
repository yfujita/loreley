# 0005 EP ごとの外部呼び出し回数・最悪時間の調査(フェーズ 2 の入力 その 1)

- 日付: 2026-12-05
- 担当: 調査用サブエージェント(読み取りのみ。実装を正とした)。メインエージェントが保存した
- 目的: 整合確認(K1〜K13)で使う、Admin API の各 EP の OpenSearch・Crawler 呼び出しの回数・順序・最悪時間を実装で確定する
- 略記: api = `apps/api/src/loreley_api/`、crawler = `apps/crawler/src/loreley_crawler/`、venv = `apps/api/.venv/lib/python3.*/site-packages/`(opensearch-py 3.2.0、urllib3 2.8.0、anyio 4.16.0)
- 判定は 0006 以降で行う。本書は事実の記録

## 0. 共通の前提

### 0.1 api の同時実行と待ち

- 各 OpenSearch 呼び出しは `runner.run(CATEGORY_OPENSEARCH, …)`。1 呼び出しごとにトークンを取って返すので、呼び出しは直列。並列に呼ぶのは EP-13 だけ
- `run` は `to_thread.run_sync(..., limiter=…)`(`common/concurrency.py:49-51`)
- トークン待ちに上限はない(`async with limiter`。venv `anyio/_backends/_asyncio.py:2743`)
- 期限があるのは `run_all`(EP-13)だけ(`concurrency.py:53-80`)。`move_on_after` の使用は `concurrency.py:74` の 1 か所のみ。`wait_for`・`asyncio.timeout`・`fail_after` は使われていない
- **EP-13 以外に、EP 全体の期限はない**
- 区分の上限は `concurrency.py:28-33`(opensearch 16 / crawler 4 / probe 8 / opensearch_request 4)

### 0.2 1 回の OpenSearch 呼び出し(読み取り用クライアント)の最悪時間 T1

設定 `config.py:93-94`(10.0 秒、再試行 2)、クライアント生成 `infrastructure/opensearch/connection.py:84-95`(`timeout=10`、`max_retries=2`、`retry_on_timeout=False`、`retry_on_status=(429,500,502,503,504)`)。

- urllib3 は `Timeout.from_float(10)` で、接続 10 秒と読み取り 10 秒が別々の上限(合計の上限ではない。venv `urllib3/util/timeout.py:173-186`)。読み取りは 1 回の recv ごとの上限
- 1 試行の最悪は接続 10 + 読み取り 10 = 20 秒
- 再試行の分岐(venv `opensearchpy/transport.py:414-455`):
  - 読み取りタイムアウトは `ConnectionTimeout`(`connection/http_urllib3.py:293-294`)。`retry_on_timeout=False` なので再試行しない
  - 接続系 `ConnectionError`(`ConnectTimeoutError`・接続拒否・名前解決失敗・SSL を含む)は必ず再試行
  - `retry_on_status` に入る応答(429・500・502・503・504)も再試行
  - 再試行の間に待ちはない(`sleep` が transport.py にない。単一ホストなので `DummyConnectionPool`、`mark_dead` は何もしない。`connection_pool.py:296-319`、`transport.py:257`)

| 障害の種類 | 1 呼び出しの最悪 T1 |
| --- | --- |
| 読み取りタイムアウト(接続は受けるが応答しない) | 10 秒(再試行なし) |
| 接続タイムアウト(接続できず黙る) | 10×(1+2) = 30 秒 |
| 接続拒否・名前解決失敗 | 約 0 秒(3 回即失敗、待ちなし) |
| 429/5xx が続く | 各試行が 10〜20 秒かかれば最大 60 秒(理論上限)。応答が速ければ約 0 秒 |
| 理論上限(接続 10 + 読み取り 10 を 3 試行) | 60 秒 |

- DNS の `getaddrinfo` は urllib3 の `Timeout` の対象外(`util/connection.py:60`)。名前解決が詰まる場合の時間は上限なし。実環境の時間は未確認

### 0.3 失敗時の打ち切り

- 主たる読み取りが失敗すると、後続を呼ばず 503
- 付随する読み取りの失敗は 200 + `unavailable` で処理が続く
- 「OpenSearch が全面停止」の最悪は T1 程度(10 秒か 30 秒)。「全呼び出しが遅いが成功する」場合の最悪は、回数 × (1 呼び出しの成功時間)の合計

## A. api の EP ごとの表

凡例: N = OpenSearch 呼び出し回数(全部直列)。「合計の上限」は T1 = 10 / 30 / 60 秒を当てはめた N × T1。EP 全体の期限は EP-13 以外すべて「なし」。

| EP | 処理の概要 | OS 呼び出し(回数・順序・区分) | Crawler 呼び出し | 合計の上限(10 / 30 / 60 秒換算) | 根拠 |
| --- | --- | --- | --- | --- | --- |
| EP-01 | データソース一覧 | N=1(ソース 0 件)/ 3(実行中ジョブなし)/ 4 / 6(実行中あり)。直列、区分 opensearch。① `sources.list_all`(search 1、size=10,000 で全件)② `jobs.latest_by_source`(search+集計 1)③ `search_index.count_by_source`(search 1)④ stalled 判定(実行中ジョブがあるときだけ `get_locks` mget 1。ロック不一致なら確認読みで `get_locks` + `get_jobs` の mget 2 を追加)。①の失敗は 503 で即打ち切り、②③④の失敗は 200 で続行 | なし | N=6 で 60 / 180 / 360 秒。N=3 で 30 / 90 / 180 秒。障害時(①が失敗)は T1 | `admin/services/source_catalog.py:97-142`、`stalled_check.py:72-136`、`infrastructure/opensearch/sources_reader.py:19-41`、`queries.py:77-86`(`MAX_SOURCES`=10,000) |
| EP-02 | 詳細 | N=4〜8。直列。① `sources.get`(mget)→ ② ロック(`get_locks` 1 + ジョブ `get_jobs` 0〜1。ロックに `job_id` があるときだけ)→ ③ `latest_by_source` 1 → ④ stalled(0 / 1 / 3)→ ⑤ `count_for_source`(msearch 1)。①の失敗は 503、404 は 1 回で終わり | なし | N=8 で 80 / 240 / 480 秒。N=4 で 40 / 120 / 240 秒 | `source_catalog.py:144-203`、`lock_view.py:45-70`、`counts_reader.py:36-55` |
| EP-03 | 登録 | なし(入力検証のみ) | `POST /sources` 1 回。事前読み取りなし、再送なし | 接続 3 + 応答 60 = 63 秒(接続拒否は即時、接続タイムアウトは 3 秒、無応答は 60 秒で 504 `crawler_response_lost`) | `admin/services/source_commands.py:67-77`、`infrastructure/crawler_client/http_client.py:51-54,101-133`、`config.py:105-106` |
| EP-04 | 更新 | なし | `PUT /sources/{id}` 1 回 | 63 秒 | `source_commands.py:79-87`、`http_client.py:65-67` |
| EP-05 | ソース削除ジョブ起動・再実行 | `rerun_of` 指定時だけ事前に 2 回: ① `sources.get` ② `latest_by_source`(どちらも失敗で 503、Crawler を呼ばない)。Crawler が 409 `lock_held` のときは事後に `get_locks` 1 + `get_jobs` 0〜1 | `POST /sources/{id}/delete-jobs` 1 回 | 通常 63 秒。`rerun_of` ありは 2×T1 + 63 = 83(T1=10)/ 123(T1=30)秒。409 経路は(2+2)×T1 + 数秒 = 40 / 120 / 240 秒 | `source_commands.py:89-139`、`crawler_relay.py:64-98`、`crawler_mapping/translate.py:60-65` |
| EP-06 | クロール起動 | 409 `lock_held` のときだけ事後に 1〜2 回(ロック → ジョブ) | `POST /sources/{id}/crawl-jobs` 1 回 | 63 秒。409 経路は数秒 + 2×T1 | `admin/services/crawl_commands.py:28-46`、`crawler_relay.py:78-90` |
| EP-07 | ジョブ取消 | なし | `POST /jobs/{id}/cancel` 1 回 | 63 秒 | `crawl_commands.py:48-56` |
| EP-08 | ロック解放 | 409 `lock_in_use` のときだけ事後に 1〜2 回 | `DELETE /sources/{id}/lock` 1 回 | 63 秒。409 経路は数秒 + 2×T1 | `crawl_commands.py:58-67` |
| EP-09 | ジョブ一覧 | N=1〜4。① `list_jobs`(search 1、`from`+`size` ≤ 10,000+100)→ ② stalled(実行中があるときだけ 1、不一致なら 3)。①の失敗は 503 | なし | N=4 で 40 / 120 / 240 秒。障害時は T1 | `admin/services/job_queries.py:66-115`、`admin/routers/request_input.py:111-115` |
| EP-10 | ジョブ詳細 | N=1〜7。① `get_jobs` → ② stalled(running のときだけ 1 or 3)→ ③ `latest_crawl_id`(crawl のみ search 1)→ ④ `sources.get`(判定後に failed かつ crawl のときだけ。確認読みでジョブが failed に変わった場合に running 経路でも発生しうる)→ ⑤ `deletions.get_result`(crawl かつ queued 以外で mget 1)。running の crawl で不一致なら ①+3+③+⑤=6、確認読みで failed に変わると +④で 7 | なし | N=7 で 70 / 210 / 420 秒。N=6 で 60 / 180 / 360 秒 | `job_queries.py:117-254` |
| EP-11 | 文書確認(タブ別) | N=3 or 4。① `sources.get` → ② 当該タブの一覧(search 1、窓 10,000 以内)→ ③ 他タブ件数 + 登録文書数(msearch 1、4 サブ要求)→ ④ skipped タブだけ `existing_ids`(search 1、ID ≤100)。①②の失敗は 503、③④は 200 で続行 | なし | N=4 で 40 / 120 / 240 秒 | `admin/services/document_review.py:71-114,127-159,195-213`、`infrastructure/opensearch/ports.py:28-32` |
| EP-12 | クラスタ状態 | N=4 を 1 回の `runner.run` の中で直列(`cluster.health`・`cat.indices`・`cat.shards`・`cat.nodes`)。1 トークンを 4 呼び出しの間ずっと保持。最初の失敗で打ち切り | なし | 4×T1 = 40 / 120 / 240 秒 | `infrastructure/opensearch/cluster_reader.py:22-34`、`cluster_overview.py:32-36` |
| EP-13 | ダッシュボード | OS は `cluster.health` 1 回(probe 用クライアント)。HTTP の死活確認が最大 6 件(crawler / indexer / web + 設定された任意 3 件)。全部 `probe` の枠で並列 | なし(`/healthz` を直接取る) | 期限 = 3.0 + 1.0 = 4.0 秒(あり)。詳細は D | `admin/services/dashboard.py:37,70,82-86`、`concurrency.py:53-80` |
| EP-14 | メタ | なし | なし | 即時 | `admin/services/meta.py` |
| EP-15 | OS へ GET/HEAD 中継 | 1 回。区分 opensearch_request(上限 4)。urllib3 直接、`retries=False` | なし | 接続 10 + 読み取り 10 = 20 秒(通常応答)。応答全体の期限はなく、遅く少しずつ届く 1 MiB 上限の GET は 20 秒を超えうる | `admin/services/opensearch_request.py:48-56`、`infrastructure/opensearch/request_relay.py:61-62,91-100,150-155` |

### A-補足

1. EP-01・09・11 は、処理する件数に依存して呼び出し回数が増えない。窓の 10,000 件も `from`+`size` の 1 回の search
   - EP-09・11 は `page × items_per_page ≤ 10,000` を検証で守る(`admin/routers/request_input.py:112-115`)。`items_per_page` は 25 / 50 / 100 のみ(`admin/base/constants.py:7-9`)
   - EP-01 は size=10,000 の 1 回。ソース数が 10,000 超なら失敗(503)(`sources_reader.py:35-41`)
   - ただし 1 呼び出しのサーバー側の時間は、EP-01 の集計(全ジョブ記録を走査)、EP-09・11 の深いページなどで増える。**実測が必要**
2. EP-03〜08 の Crawler 呼び出しは常に 1 回だけ。再送しない(`retries=False`、`redirect=False`、`Connection: close`。`http_client.py:112-122`)。事前に Crawler を読むこともない。区分は crawler(上限 4)で、トークン待ちに上限はない。Crawler への接続は 3 秒、応答は 1 回の recv ごとの 60 秒(Crawler は応答を 1 回で返すので実質は応答までの待ち。`http_client.py:1-13`、`:51-54`)
3. 409 の付随情報の読み取りは Crawler が 409 を返したときだけ、応答の後に行う(`crawler_relay.py:78-90`)。無応答のときは Crawler 側で 63 秒を使い切るので走らない
4. EP-01・02・09・10 の確認読み(ロック → ジョブ)は `stalled_check.py:116-130`。件数は上表に含む

## B. Crawler 側の受付(Admin API が呼ぶエンドポイント)

### 共通の計算

- Store クライアントは `timeout=30`、`max_retries=0`、`retry_on_timeout=False`、`retry_on_status=()`(`infrastructure/opensearch/connection.py:21-24,78-95`)。1 リクエストは接続 30 + 読み取り 30 が別々の上限(理論上 1 リクエスト最大 60 秒)。通常の障害パターンは読み取りタイムアウトの 30 秒か接続タイムアウトの 30 秒
- 接続拒否・接続タイムアウト・429/5xx・401/403 はいずれも `StoreUnavailableError`(`infrastructure/opensearch/classification.py:50-69`)
- 受付の各操作は `Retrier.run`(3 回、初期 1、×2、上限 30、jitter 0.2)で包まれる(`common/retry.py:86-122`、`config.py:297-301`)。再試行前の待ちは 0.8〜1.0 と 1.6〜2.0 で合計上限 3.0 秒。HTTP ハンドラ用の Retrier は確認点なし(`main.py:149-152`)
- **Retrier の 1 操作の最悪は 30×3+3 = 93 秒**(読み取りタイムアウト型。T-03・T-51・api-base-design:226 の「約 93 秒」と一致)。接続拒否なら待ちだけで約 2.4〜3.0 秒
- 1 つの Retrier 操作の中の OS リクエスト数が複数のものがある(lock の `acquire`、`SourceStore.register` / `update`、`list_records`(refresh + search))。その場合 1 試行の最悪は 30 秒を超える
- 受付の 503 `unavailable` は `api/errors.py:155-161`。Crawler の HTTP ハンドラ全体の期限はない(`api/` 配下に timeout の記述なし)

### B-1 Crawler の各エンドポイントの Store 操作数(直列)

| エンドポイント(Admin EP) | 直列の Store 操作(Retrier 1 回 = 1 操作) | 通常時 | 全操作が尽きる前提の上限(操作数 × 93) | 根拠 |
| --- | --- | --- | --- | --- |
| `POST /sources/{id}/crawl-jobs`(EP-06)・`/delete-jobs`(EP-05) | ① ソース読み取り ② メンテナンスフラグ読み取り ③ ロック `create`(競合時は create + read を最大 3 周)④ 設定の読み直し ⑤ ジョブ記録 `create`。ロック保持済み(409)なら③の後に保持者のジョブ読み取り 1 操作を足して終わり | 5 操作(5 リクエスト) | 5 × 93 = 465 秒 | `jobs/admission.py:151-174,176-198,200-234,236-240`、`jobs/locks/lock_store.py:117-134` |
| 同上の失敗時の巻き戻し | ⑤が失敗した場合に `delete_lock_unless_taken_over`(delete + 競合時 read、最大 3 周)を 1 操作追加 | +1 操作 | ⑤の 93 + 巻き戻し 93 = 約 186 秒 | `admission.py:164-168,242-263`、`jobs/lock_cleanup.py:17-38` |
| `POST /sources`(EP-03) | 1 操作: `SourceStore.register` 全体を Retrier で包む。中身は create(AlreadyExists なら fetch)を最大 5 周 | 1〜2 リクエスト | 93 秒(1 操作)。競合の周回がすべて遅い理論値は 5×2×30×3+3 = 903 秒 | `sources/source_store.py:112-115,157-177`(`DEFAULT_MAX_CONFLICT_ATTEMPTS`=5、`:63`) |
| `PUT /sources/{id}`(EP-04) | ① ハンドラ直下の事前 fetch(1 操作)② `SourceStore.update`(1 操作。fetch + replace、競合時は最大 5 周) | 2 操作・3 リクエスト | 2 × 93 = 186 秒 | `api/routes.py:79-92`、`source_store.py:117-120,179-202` |
| `POST /jobs/{id}/cancel`(EP-07) | ① ジョブ fetch。終端・delete・存在しない: 1 操作で終わり。running: + ジョブ読み直し 1 = 2 操作。queued: + ジョブ更新(replace、競合時 read で最大 3 周)+ ロック read + ロック削除(delete、競合時 read で最大 3 周)= 4 操作 | 1 / 2 / 4 操作 | 4 × 93 = 372 秒 | `jobs/cancellation.py:80-141`、`jobs/job_updates.py:47-66` |
| `DELETE /sources/{id}/lock`(EP-08) | 外側ループ最大 3 周(`MAX_CONFLICT_ATTEMPTS`=3)。1 周: ① ロック read ② ジョブ fetch ③ 削除(delete)④(版が外れたとき)ロック再 read ⑤(実行中ジョブを failed にする経路のみ)ジョブ更新。ロックなしは 1 操作で終わり | ロックなし 1 / 孤児・終端 3 / failed 化 4 操作 | 4 × 93 = 372 秒(1 周)。競合ありは周回分(最大 3 倍)。理論値 12 × 93 = 1,116 秒 | `jobs/lock_release.py:98-124,141-189`、`common/conflict.py:9` |

### B-2 api の応答タイムアウトとの関係

api の応答待ちは接続 3 秒・応答 60 秒(`config.py:105-106`、`http_client.py:51-54`)。

- 60 秒を超える経路
  - Store のどれかの操作でタイムアウトが 2 回続けば 2×30 + 約 1 = 約 61 秒で、api の読み取りタイムアウトを超える
  - 受付 5 操作の合計では、各操作が遅いだけで 60 秒を超える
  - OS が全面停止(読み取りタイムアウト型)の場合、最初の操作が 93 秒で尽きるので Crawler は 93 秒後に 503 を返す。api は 60 秒で結果不明の 504 `crawler_response_lost` を返す。この間も Crawler は処理を続け、後でジョブやロックが作られうる
- 60 秒以内に収まる経路: 接続拒否(待ちだけで約 3 秒で 503)
- 60 秒を超えうる経路: EP-03(93 秒)、EP-04(186 秒)、EP-05・06(465 秒)、EP-07 の queued(372 秒)、EP-08(372 秒以上)
- 競合の読み直しが加わるとさらに増える(理論上限。現実的な値ではない): 受付の `acquire` は 1 試行あたり create + read を最大 3 周で最大 6 リクエスト → 6×30×3+3 = 543 秒。登録は 1 試行あたり最大 10 リクエスト → 903 秒。ジョブ更新は最大 3 周で周ごとに Retrier 1 操作

### B-3 受付途中の猶予 60 秒(K9 の入力)

- Crawler の `admitting_lock_grace_seconds` は 60 秒(`jobs/settings.py:27-29`)、api の既定も 60 秒(`config.py:115`)。同値
- ロック取得(③)の後、ジョブ記録 `create`(⑤)が完了するまでに、直列で④と⑤の 2 操作がある。各操作は最大 93 秒。ロック取得リクエストの応答待ち 30 秒を含めると、`acquired_at` からジョブ記録作成までは最大で約 30 + 93 + 93 ≒ 216 秒の窓がありうる(理論上限)
- 猶予 60 秒は通常時には足りるが、OS 遅延時はこの窓より短い。この間にジョブ記録がないロックは孤児ロックとして解放されうる、または `lock_state` が `orphan` になりうると読める(判定の実機確認は未確認)

## C. Crawler 起動時の回復(`jobs/recovery.py`)

- すべて直列の同期処理(`StartupRecovery.run`、`jobs/recovery.py:61-74`)。`start_components` が、回復の完了後に uvicorn を作って起動する(`main.py:255-269,351-356`)。**回復が終わるまで `/healthz` を含めて接続できない**。回復が例外で終わるとプロセスが終了し、`restart: unless-stopped` に任せる(Dockerfile:93-104 のコメント)
- 操作の列:
  1. `list_running` を Retrier で 1 操作。内部は `refresh` + `search` の OS リクエスト 2 回(`infrastructure/opensearch/opensearch_repository.py:80-101`)
  2. 実行中ジョブごとに `apply_job_update` 1 操作(replace、競合時 read)。通常 0〜1 件
  3. `list_locks` を Retrier で 1 操作。内部は refresh + search の 2 リクエスト(`jobs/locks/lock_store.py:102-115`)
  4. ロックごとに `_is_stale` でジョブ fetch 1 操作。古いロックなら `delete_lock_unless_taken_over` 1 操作
- 操作数 = 1 + R + 1 + L + S(R=実行中ジョブ数、L=ロック数、S=削除するロック数)。何もない場合は最小 2 操作(4 リクエスト)。前回クラッシュで running ジョブ 1 件とそのロック 1 件の典型は 1+1+1+1+1 = 5 操作(7 リクエスト)
- 最悪時間:
  - 操作 1 つが尽きる上限は 93 秒。list 系は 1 試行が最大 2 リクエストなので、理論上 2×30×3+3 = 183 秒
  - どの操作でも 1 つが 93 秒かけて失敗すれば回復は例外で終了し、後続は走らない
  - 「遅いが成功する」回復の合計は、最小構成で 2×93 = 186 秒、典型の 5 操作で 5×93 = 465 秒(上限)
- 設計記述との突き合わせ(T-51・T-03):
  - Dockerfile:93-104 は「1 リクエスト最大約 93 秒。start-period 180 秒は最悪リクエスト約 2 回分(約 186 秒)」。最小構成(2 操作)とは合うが、前回クラッシュの典型(5 操作、上限 465 秒)とは合わない。list 系は 1 操作が 2 リクエストなので 93 秒の単位にも当たらず、上限は 183 秒
  - api 側の記述(`admin-api-architecture-v0.3.md:412`、`api-base-design-v0.3.md:368`)の「最大約 3 分」は最小構成 2 操作と一致

## D. EP-13(ダッシュボード)

- 並列度: 確認は最大 7 件(HTTP 3 件 + 任意 3 件で最大 6 件、OS の `cluster.health` 1 件を足して 4〜7 件。api 自身は常時 normal で確認しない。`dashboard.py:102-113`)。全部 `probe` 区分で `run_all`(`dashboard.py:82-86`)、上限 8 に収まるので同時に走る。別の EP-13 リクエストが重なって 8 を超えた分はトークン待ちになる
- 期限: `probe_timeout_seconds + 1.0` = 4.0 秒(`dashboard.py:37,70`)。期限までに終わらなかった確認、およびトークン待ちだった確認は `Abandoned`(`undetermined`/`timeout`)(`dashboard.py:128-131`)
- 各 probe の最悪:
  - HTTP: `urllib3.Timeout(total=3.0)`(`infrastructure/probes/http_probe.py:33`)。接続 3 秒、読み取りは 3 秒から接続にかかった時間を引いた残りで合計 3 秒(venv `urllib3/util/timeout.py:246-275`)。名前解決は対象外
  - OS `cluster.health`: プローブ用クライアントは `timeout=3.0`、`max_retries=0`、`retry_on_status=()`(`infrastructure/opensearch/connection.py:63-70`)。接続 3 + 読み取り 3 が別々なので最悪 6 秒(`health_probe.py:41-57`)
- 期限後に残るスレッド: `run_one` は `abandon_on_cancel=True`(`concurrency.py:68-70`)。期限(4 秒)で放棄されたスレッドは中断できず自身のタイムアウトまで走る。トークンは放棄の時点で返る(venv `anyio/_backends/_asyncio.py:2743-2779`)
  - HTTP の確認は 3 秒以内(名前解決を除く)に終わるので、期限後に残らない見込み
  - OS の確認は最悪 6 秒なので、期限後に最大 1 スレッドが約 2 秒(6−4)残りうる
  - 放棄されたスレッドは `probe` の上限 8 の外に残りうるが、ポーリング間隔 30 秒なので積み上がらない見込み
  - 名前解決が長引く場合は上限なし。実環境の長さは未確認
- 設計との差異: 設計(`admin-api-architecture-v0.3.md:664-665`、`admin-api-module-structure-v0.2.md:150`)は「opensearch は最大約 6 秒(接続 3 + 読み取り 3)」で実装と一致。**0004 の T-37 の「opensearch の再試行を含む」は不正確**(実装は `max_retries=0` で、6 秒は再試行ではなく接続 3 + 読み取り 3)

## E. Crawler → Indexer(Crawler 側から見た最悪)

### 設定値

- 接続タイムアウトは 10 秒で全 API 共通(`infrastructure/indexer_client/config.py:41`)。API ごとの読み取りタイムアウトは同 `:16-23`
- Retrier は最大 3 回・1→2 倍・上限 30・jitter 0.2(`config.py:297-301`)
- 呼び出し側のリトライは `IndexerCaller._call`(`crawl/indexer_calls.py:166-186`)の `retrier.run(..., is_retryable_result=IndexerUnavailable)`。再送対象は 500 / 503 / 接続エラー / タイムアウト(`http_client.py:98-99,246-266`)。それ以外は即失敗。クライアント自体は `retries=False` で二重にならない
- 1 呼び出し(1 回の Retrier)の最悪は 3×T + 3(T は読み取りタイムアウト。待ちは 1+2 = 最大 3 秒)

| API | T(秒) | 3×T+3(秒) | 備考・根拠 |
| --- | --- | --- | --- |
| 開始通知 `start_crawl` | 30 | 93 | `indexer_calls.py:68-82` |
| 終了通知 `finish_crawl` | 30 | 93 | 尽きたら `finish_notice_failed`(`indexer_calls.py:102-117`) |
| `report_last_seen`(1 リクエスト) | 60 | 183 | 500 件ごとに分割(`:84-87`)。`update_conflict` の再送が文書単位で最大 3 周(`:133-144`、待ち 1+2 秒)。理論値 3×183+3 = 552 秒/分割 1 つ |
| `register_documents`(バッチ) | 300 | 903 | 1 バッチは最大 20 文書(`crawl/settings.py:28`)。理論値 15 分 |
| `get_crawl_status` | 30 | 30(Retrier なし。1 回のみ) | `indexer_calls.py:119-121`。失敗の連続が 3 回で打ち切り |
| `discard_deletions` | 600 | 1,803(約 30 分) | `source_delete/executor.py:88-90` |
| `delete_documents` | 4,200 | 12,603(約 3.5 時間) | 同 `:91-93` |
| `delete_deletion_records` | 60 | 183 | 同 `:95-99` |

### 文書ごとの再送(T-50 の根拠)

- `BatchRegistrar.register`(`crawl/batch_registration.py:133-150`)は、Indexer がバッチ応答で文書単位に失敗を返した文書だけを再送する。対象は `document_rejected`・`write_conflict`・`update_conflict`
- 文書ごとに試行回数を数え、上限は `IndexerCaller.max_attempts` = Retrier の `max_attempts` = 3(最初の 1 回を含む。再送は最大 2 回。`batch_registration.py:142-144,177-179`、`indexer_calls.py:63-66`)
- 再送の前に `wait_before_resend(round)`(`indexer_calls.py:123-126`)でリトライと同じバックオフ(1 秒、2 秒、jitter 0.2)を待つ
- 再送の 1 周は、失敗した文書だけをまとめた `register_documents` 1 回。これ自体も 500/503/タイムアウトなら Retrier で最大 3 回試行する。リクエスト単位と文書単位は別々のカウント
- 1 バッチの理論上限は 3 周 × (3×300+3) + 待ち 3 秒 = 2,712 秒(約 45 分)
- 設計: `crawler-architecture-v0.5.md:567,573`(CA-P-68)で確認(0004 の T-50 の「設計上の根拠は未確認」を解消)

### 削除状態のポーリング

- 間隔 5 秒、全体の上限 1,800 秒(`crawl/settings.py:33-35`)。失敗が連続 3 回で打ち切り(`status_polling.py:95-136,160-195`)
- 上限は応答のたびに判定するので、最後の 1 回の分だけ超過しうる(30 秒程度)
- 1 回の呼び出しの最悪は接続 10 + 読み取り 30 = 最大 40 秒(通常 30 秒)。ポーリング全体の最悪は約 1,800 + 40 秒

### 1 ジョブ内の呼び出し回数(参考)

開始 1、`last-seen` は 500 件チャンクごとに 1 以上、バッチ登録は 20 件ごとに 1 以上、終了 1、ポーリングは最大約 360 回。件数 N に対し ceil(N/500) + ceil(N/20) + 2 + ポーリング が最低ライン。

## 設計と実装の食い違い・要注意点(調査の報告)

1. 0004 の T-37「opensearch の再試行を含む」は誤り(D 参照)
2. Dockerfile:93-104 の「1 リクエスト = 93 秒」「回復は最悪リクエスト約 2 回分」は、実装と合わない点がある(C 参照。list 系は 1 操作 2 リクエストで上限 183 秒、前回クラッシュの典型は 5 操作)
3. `api-base-design-v0.3.md:226` の「受付は複数の読み書き」は、実装では crawl-jobs・delete-jobs が 5 操作、cancel が最大 4 操作、release が最大 4 操作(周回あり)。最悪はすべて api の 60 秒を超える
4. 設計(`admin-api-architecture-v0.3.md:792`)の「EP-02 のように複数の読み取りが続く EP の最悪は合計」は実装と一致。回数は実装で確定(EP-02 は 4〜8、EP-10 は 1〜7)。EP-10 の 7 回(確認読みでジョブが failed に変わった場合の `sources.get`)が設計に書かれているかは未確認
5. 設計 8.1(`:766-782`)は `opensearch` 区分の使用を「EP-01・02・09〜12、409 の付随情報」とするが、実装では EP-05 の `rerun_of` 事前検証(`sources.get`・`latest_by_source`)も `opensearch` 区分
6. `crawler` 区分(上限 4)のトークン待ちに上限がない(AAA-U-7 の未決事項のまま)

## 未確認事項

- DNS(`getaddrinfo`)の実際の遅延時間(urllib3 の `Timeout` の対象外であることはコードで確認、実環境の長さは未確認)
- クライアント切断(nginx の 45 秒/90 秒切断)で uvicorn がハンドラをキャンセルするか、トークン待ちが解除されるか
- OpenSearch サーバー側の 1 呼び出しの実時間(EP-01 の集計、EP-09・11 の深いページ、EP-12 の cat の大きさ)。実測が必要
- Crawler 側の `_delete_document_records`(`source_delete/executor.py:94`)の Store 操作数。Admin API の受付経路に絞ったため未調査
- 受付の猶予 60 秒を超える窓(B-3)で、実際に孤児扱いされる挙動の実機確認
- Crawler のハンドラは同期 `def` で FastAPI のスレッドプール(既定 40)で動く。この上限が先に詰まる条件は未確認
- EP-12 の `cat.*` が大きい場合の応答読み取りの時間(読み取りは 1 recv ごとの 10 秒)

## 次のアクション

- Indexer 側の調査(K6・K7 の入力)の結果を、別の作業記録(0006 の想定)に保存する
- そのうえで整合確認表(K1〜K13)を作る
