# 0006 Indexer 側の OpenSearch 呼び出し回数・最悪時間の調査(フェーズ 2 の入力 その 2)

- 日付: 2026-12-05
- 担当: 調査用サブエージェント(読み取りのみ。実測なし。数値は設定値とソースからの導出)。メインエージェントが保存した
- 目的: K6(Crawler→Indexer)・K7(Indexer→OpenSearch)・K10・K11 の入力。Indexer の各 API の内側の最悪時間を、Crawler 側の外側タイムアウトと比べられるようにする
- 判定は 0007 で行う。本書は事実の記録

## 0. 結論(調査の報告)

- OpenSearch 呼び出し 1 回の最悪は 90 秒(T1)。start・finish・status の外側 30 秒、last_seen・delete_deletion_records の外側 60 秒を、1 回だけで超える
- 他の API は OpenSearch を何回も直列に呼ぶ。「全呼び出しが最悪」の式の値は、register_batch・discard・delete_documents でも外側を超える
- **内側の最悪 ≦ 外側が構造的に保証される API は 8 つ中 1 つもない**。守られるのは OpenSearch が通常の速さのときだけ
- Crawler がタイムアウトしても Indexer の元の処理は止まらない。再送は排他で後ろに並ぶ(待ちに期限なし)
- uvicorn は処理中の HTTP リクエストの完了を期限なしで待つ。その待ちはワーカー停止より先に行われる

## 1b. OpenSearch 呼び出し 1 回の最悪 T1

### 通常クライアント(`infrastructure/opensearch/connection.py:85`、`config.py:61-62`)

- timeout=30、max_retries=2、retry_on_timeout=True、retry_on_status=(502,503,504)
- 試行は最大 3 回(`opensearchpy/transport.py:414`)。判定は `transport.py:437-455`(`ConnectionTimeout` は retry_on_timeout に従う / `ConnectionError` は常に再試行 / 上記ステータスも再試行)
- 単一ホストなので `DummyConnectionPool`(`transport.py:257`)。`mark_dead` は何もせず、再試行の間の待ちはない
- urllib3(`http_urllib3.py:225,281,293-296`): プール既定の `Timeout.from_float(30)` は connect=30、read=30 を別々に持つ(`urllib3/util/timeout.py:186`)。読み取り待ちは 1 回の recv ごと。urllib3 自身の再試行は `Retry(False)` で無効。`ReadTimeoutError` だけが `ConnectionTimeout`、接続タイムアウト・接続拒否は `ConnectionError`(retry_on_timeout に関係なく再試行)

| ケース | 1 回の最悪 |
| --- | --- |
| 読み取りタイムアウト | 30 × 3 = **90 秒** |
| 接続タイムアウト | 30 × 3 = 90 秒 |
| 接続拒否 | 約 0 秒(3 回即時) |
| 502・503・504 | 各応答が最大 30 秒で再試行の待ちなし。90 秒以内 |
| 500・429・その他 4xx | 再試行なし。最大 30 秒 |
| 理論上の上限 | 各試行で connect 30 + read 30 = 180 秒(実際に起きるかは未確認) |

### delete_by_query 専用クライアント(`connection.py:61-72`、`search_index_adapter.py:167-183`)

- request_timeout=600 を呼び出しごとに渡す。transport は retry_on_timeout=False、retry_on_status=()、max_retries=2
- 読み取りタイムアウトは再試行しない。応答が実行完了まで返らないので、T1dbq = **600 秒**で `UnavailableError`(503)
- 接続エラー(接続リセット・接続タイムアウト)は最大 2 回再試行される。理論上 600 × 3 = 1800 秒
- OpenSearch 側の `timeout` パラメータは付けていない。クライアントが切れた後にサーバー側で dbq が続くか、キャンセルされるかは未確認

## 1a・c・d: API ごとの表

- 呼び出しはすべて直列(並列なし)
- 「式」は全呼び出しが T1=90 秒の場合の値(厳密な上限)。「必要平均」は、外側に収まるために OpenSearch 1 回あたりの平均時間が超えてはいけない値(外側 ÷ 回数)
- 略称: G=GET、I=index(書き込み)、R=refresh、S=search、C=count
- 競合(409)時の読み直しは `retry_after_conflict`(`results.py:67-78`)で最大 1+3=4 試行。start の `_advance_generation` と finish は 4 試行(`write_conflict_max_rereads`=3)、登録は文書ごとに最大 4 回の読み直しループ(`registration.py:144`)。last_seen の update はサーバー側 `retry_on_conflict`=3

| API(Crawler の外側) | Indexer 内の OpenSearch 呼び出し(通常クライアント) | 式と値 | 判定 | 根拠 |
| --- | --- | --- | --- | --- |
| start_crawl (30) | 新規: G result 1、G generation 1、I generation 1、list(R+S)2、I result 1 = **6 回**。再送(結果あり)は G 1 回。旧い未終了結果が N_old 件あれば 1 件につき G+I+prune(R+S+delete≤1)=4〜5 回を追加(N_old=1 なら 11 回) | 6×90=**540 秒**(N_old=1 で約 990 秒)。再送は 90 秒。必要平均 5 秒(6 回)、2.7 秒(11 回) | 超える | `start.py:54-63,65-85,87-106`、`results.py:112-122,205-235` |
| finish_crawl (30) | `enumeration_completed` の初回: G+I = **2 回**。再送は G 1 回。failed・cancelled は G+I+prune(2〜3 回)で 4〜5 回。ソース単位ロックの中で実行(`finish.py:71`) | 2×90=**180 秒**(failed・cancelled は 450 秒。競合時は最大 4 試行で 8 回=720 秒) | 超える | `finish.py:66-77,79-126`、`results.py:205-235` |
| get_crawl_status (30) | G 1 回。結果が `running` で終了通知を受理済みなら、さらに list(R+S)2 回 = **3 回**。ロックなし | 3×90=**270 秒**。必要平均 10 秒 | 超える | `status.py:48-80`、`results.py:154-167` |
| report_last_seen (60) | admission の G 1 回 + 文書ごとに (G ロック文書 1 + update 1) = **1+2M 回**。M は ID 数。Crawler の既定は 500 で 1001 回、Indexer の上限は 1000 で 2001 回。登録と同じソースロックを使う | 1001×90=**90,090 秒**。必要平均は M=500 で約 60 ミリ秒。ロック待ちが加わる | 超える | `last_seen.py:51-65,73-87`、`ownership.py:14-21`、`search_index_adapter.py:101-124`、`settings.py:27` |
| register_documents (300) | admission の G 1 回 + 文書ごとに G ロック 1 回 + 読み直しループ(1 回あたり G+I 2 回、変更なしで last_seen が古いと update も)。新規・更新の文書で 3 回、競合時は最大 1+4×2=9 回。Crawler のバッチは 20 文書(`settings.py:28`)。ほかに抽出の CPU 時間(OS 呼び出し外) | 通常 1+20×3=**61 回=5,490 秒**。競合最悪 1+20×9=**181 回=16,290 秒**。必要平均 通常 4.9 秒、競合最悪 1.7 秒。抽出だけで 20 MiB の巨大 HTML は約 40 秒(README:293) | 超える | `registration.py:85-151,205-231`、`routes.py:131-154` |
| discard_deletions (600) | ソース単位の `hold_priority` で、実行中の削除バッチの完了を待つ。その後 list(R+S)2 回 + 対象 1 件につき G+I+prune(2〜3 回)の 4〜5 回 + 確認の list 2 回。対象 1 件なら自分の分は約 9 回。最大 20 ラウンド(discard_max_attempts) | 自分の分 9×90=810 秒。バッチ待ちは下記 | 超える | `source_deletion.py:52-84`、`exclusion.py:44-59` |
| delete_documents (4200) | 最大 6 周(1+delete_by_query_max_reruns 5)。1 周あたり通常クライアントが G ロック・R・R・C の 4 回 + dbq 専用クライアントが 1 回。周の間の待ちなし | 6×(4×90 + 600)=**5,760 秒**。dbq だけ最悪なら 6×600=3,600 秒で、残り 24 回に使えるのは 600 秒(平均 25 秒/回) | 厳密な最悪は超える | `source_deletion.py:86-107`、`search_index_adapter.py:164-183` |
| delete_deletion_records (60) | G ロック 1 回、list(R+S)2 回、結果 N 件を 1 件ずつ delete、`deletion-{source_id}` の delete 1 回 = **N+4 回**。結果 N は保持件数 20 件 + 未終了分で、N≈20 なら 24 回。ロック・排他なし | 24×90=**2,160 秒**。必要平均 2.5 秒 | 超える | `source_deletion.py:109-122`、`results.py:237-270`、`store_adapter.py:36-59,76-77` |

- discard が待つ削除バッチ 1 回は、reread・maintenance・advance の 3 回に 100 文書 × 2 回(G+delete)を足した約 203 回。90 秒で掛けると 1 バッチ約 18,270 秒(文書ごとの再試行は含まない)。バッチの上限は設定の `deletion_batch_size`=100(`executor.py:119,166-177,195-216`)。判定フェーズ(件数取得・対象の取り込み)は排他の外なので discard はそれを待たない

### 最悪の式は上限であり、同時には成り立ちにくい(報告の注記)

- OpenSearch が落ちていれば、最初の失敗で `UnavailableError`(503)になり、リクエストは最大 90 秒で終わる。例外として終端遷移後の prune(`results.py:274-285`)は失敗を握りつぶして続行する
- 式が成り立つのは、全呼び出しが「2 回失敗して 3 回目に成功」を繰り返す場合

### Crawler がタイムアウトして再送したときの Indexer 側

- **元の処理は走り続ける**: ハンドラは同期 `def` で starlette の `run_in_threadpool`(`starlette/concurrency.py:36-38`)。`anyio.to_thread.run_sync` を `abandon_on_cancel` なしで呼ぶので、切断後も最後まで走ると読める(実 uvicorn 経由の切断は未確認。README:309 も未確認)。スレッド上限は anyio 既定 40(Indexer のコードに指定なし)
- **再送は排他で待つ。待ちに期限はない**:
  - `register` と `last_seen` は documents の `SourceLocks`(`threading.Lock`)で直列(`registration.py:98`、`last_seen.py:59`)
  - `start` と `finish` は crawl_runs の別の `SourceLocks`
  - `discard` と `delete_documents` は `SourceBatchExclusion.hold_priority`
  - `get_status` と `delete_deletion_records` に排他はない(後者は並行しても `_was_deleted` が NotFound を成功扱いにするので壊れない)
  - 待ち時間も Crawler の読み取りタイムアウトに数えられる(README:293 に「Crawler のタイムアウトと再送が重なりうる」とある)
- **冪等性**:
  - start: 同じ `crawl_id` で内容一致なら成功(`start.py:123-145`)。結果の作成を最後のコミット点にして、途中失敗後の再送でも世代の更新と整理を飛ばさない設計(`start.py:9-12`)
  - finish: ダイジェスト比較で冪等(`finish.py:152-156`)
  - last_seen: max 比較で冪等
  - register: 変更なしの文書は書かない。ただし再送で `created` が `unchanged` と返りうる(設計 K50)
  - discard・delete_documents・delete_deletion_records: 冪等と明記(`routes.py:181-221` の docstring)
- **二重実行で壊れる経路は、コードの範囲では見つからなかった**。注意点: ゾンビ化した登録バッチが Crawler の失敗後も走り続ける。admission は先頭で 1 回だけ確認し(`registration.py:99`)、文書ごとにロック所有を確認する(`registration.py:118`)ので、ロック解放後の書き込みは文書単位で止まる。ゾンビの間、同じソースの新しい登録・last_seen が待たされる。delete_documents が走っている間は、削除ワーカーが同じソースの次のバッチを `hold_batch` で待つ

## 2. 削除ワーカー(`crawl_runs/deletion/`)

- ワーカーは全ソース直列で、キューの先頭 1 件だけを処理(`worker.py:66-85`)。待ち行列が空のときは `deletion_poll_interval`=2.0 秒ごとに list(R+S)2 回(`worker.py:116-123`)
- 1 件の削除サイクルの OpenSearch 呼び出し回数(競合・再試行なし): **14 + P + ⌈E'/1000⌉ + 3⌈T/100⌉ + 2T**
  - T は削除対象数、P は取り込み検索のページ数((取り込み件数 ÷ 1000)の切り捨て + 1)、E' はスキップ・サイズ超過 ID の数
  - 内訳: 先頭の list 2 回、`fetch_result` 1 回、`preceding_results` 2 回、maintenance 1 回、`_mark_judging` 1 回。判定が R・C・`count_existing_ids`・検索 P 回・C。バッチごとに reread・maintenance・advance の 3 回と文書ごとの G+delete の 2 回。最後に終端遷移 1 回と prune の 2〜3 回
  - ワーカーは `delete_by_query` を使わない(dbq を使うのはソース削除 2(delete_documents)だけ)
- 所要時間の概算は「この回数 × OpenSearch 1 回の平均時間 t」。T=1,000 件で約 2,030 回。上限の `max_deletion_targets`=200,000 件で約 406,000 回(t=5 ミリ秒で約 2,030 秒。ポーリング上限 1,800 秒を超える)。1,800 秒に収まる T は t=5 ミリ秒で約 17 万件、10 ミリ秒で約 8.8 万件、20 ミリ秒で約 4.4 万件(t は未測定の導出値)
- 文書ごとの削除エラーの再試行: 最大 3 回、間のバックオフは約 1 秒と約 2 秒(0.5〜1.0 倍のジッタ。`executor.py:179-193,234-238`)。直らなければ `failed(delete_error)` で終端
- 全体異常(`UnavailableError` など)では結果は `running` のまま、同じ結果を最初から再判定(deleted_count は引き継ぐ)。次の走査までの待ちは連続失敗 k に応じて 2×2^k 秒(4、8、16、…、256、以降 300 秒。`worker.py:87-94`)。`failed` に倒れる上限はない(`worker.py:7-11`)。OpenSearch 回復から最大 300 秒の遅れがありうる
- Crawler 側との関係: 終了通知からの全体の所要時間は、先行する他ソースの削除サイクルの合計と自分のサイクル(起床通知がなければ最大 2 秒遅れ、全体異常があればバックオフが加わる)。Crawler は `polling_timeout` 1,800 秒で打ち切る(5 秒間隔、各呼び出しは 1〜3 回の OpenSearch 呼び出し、失敗の連続上限 3 回。`status_polling.py:81-108`)。打ち切ってもジョブの status は変えず、Indexer 側の削除は続く(`status_polling.py:9`)。Crawler 側の確認結果は `unconfirmed`
- ソース削除との関係: delete_documents の間は `hold_priority` を握る(`exclusion.py:44-59`)。同じソースの削除結果を処理中のワーカーは次のバッチで `hold_batch` を待つ(`exclusion.py:26-42`)。**この待ちに期限も停止判定もない**。ワーカーが全ソース直列なので他ソースの削除も止まる(コードからの読み。実機未確認)
- delete_documents の外側の合計は、Crawler 側 Retrier が 3 回なので最大 3 × 4,200 秒 + バックオフ約 3 秒。設計の 4,200 秒は「600 × 6 = 3,600 に余裕」という根拠(crawler-architecture 11 章)で、dbq 以外の 24 回の呼び出しを含めていない

## 3. Indexer の起動

- 起動時の OpenSearch 呼び出しは `fail_unfinished_crawls_after_restart` だけ(`main.py:171`、`restart.py:29-61`)。list(R+S)2 回 + 未完了の結果 1 件につき G+I+prune の約 5 回。式は 2 + 5×(未完了件数)。10,000 件に達すると繰り返す。索引の存在確認や回復の呼び出しはない
- 最悪は 0 件で 2 回 × 90 秒 = 180 秒(厳密な上限)。無反応なら最初の呼び出しが約 90 秒で失敗、接続拒否なら即失敗
- lifespan が例外を送出すると uvicorn は `sys.exit(3)` で終了(`uvicorn/server.py:117-118`、`uvicorn/main.py:639`)。compose の `restart: unless-stopped` に任せる(`compose.yaml:163`)。Docker の再起動の間隔(指数バックオフ)はリポジトリ内で未確認
- lifespan の起動がソケット作成より先なので、整理が終わるまで接続は拒否される
- 180 秒(最悪)は start-period 120 秒を超える。起動に失敗してプロセスが終了するなら start-period は関係しない。OpenSearch が遅いが応答する場合は 2 回で 120 秒を超えうる(Dockerfile のコメントと README:46 は式と合う)。start-period を超えると healthcheck の失敗が retries=3 に数えられ始める(間隔 15 秒で約 45 秒後に unhealthy)。再起動の契機にはならない

## 4. /healthz

- `routes.py:50-60` の同期 `def` で固定値 `{"status":"ok"}` を返す。OpenSearch を呼ばない。期限もない。起動中は `ready` が立つまでミドルウェアが 503 を返す(`middleware.py:51-53`)が、実際は接続拒否
- HEALTHCHECK のコマンドは `urllib.request.open(..., timeout=3)` で、Docker 側 timeout 5 秒の内側(`Dockerfile:96`)
- OpenSearch が落ちていても /healthz は 200 を返す
- 同期ハンドラのため、スレッドプール(anyio 40)を 1 つ使う。待ちのスレッドで埋まると遅れるが、Crawler は直列なので現実的には起きにくいと見る(未確認)。GIL の影響(CPU 重い抽出中の応答)は未確認

## 5. Indexer の停止

- 順序: (1)uvicorn が受け付けを止め、処理中のリクエスト完了を待つ、(2)lifespan 終了。`timeout_graceful_shutdown` は未指定(None)なので(1)の待ちに期限がない(`uvicorn/server.py:281-312`、`main.py:238-244`)
- (2)は後に登録したものから先に実行: `ready.clear`、`summarization.stop`、`deletion.stop`(join 10 秒)、`close_connections`(`main.py:169-181`)。要約が無効なら即時
- 処理中の HTTP リクエストが残っていれば(1)で待ち続け、ワーカーの停止処理に進まない。`stop_grace_period` 30 秒(`compose.yaml:165`)で SIGKILL されると `deletion.stop` も `close_connections` も走らない。30 秒以内に終わるのは「リクエストの残り時間 + deletion.stop の最大 10 秒」が 30 秒に収まる場合だけ
- compose.yaml:164 のコメントは「削除バッチの完了待ち」だけを理由にしており、HTTP リクエストの完了待ちは考慮されていない(README:48、:202 も同様)
- ワーカーは文書ごとには停止を見ない。停止判定はバッチの間(`executor.py:120`)と再試行の待ちの後(`executor.py:185`)だけ。バッチは最大 100 文書 × 2 回で、通常は約 1 秒だが OpenSearch が遅いと join 10 秒を超える。join が時間切れになるとそのまま `close_connections` が走り、ワーカー(デーモンスレッド)は打ち切られる。閉じたプールでワーカーが何をするかは未確認
- 中断後の再開の安全性: 登録・last_seen は文書ごとの書き込みが独立で再送は冪等。削除結果は `running` のまま残り次回起動時の整理で `failed(indexer_restart)`(`restart.py:44-59`)。deleted_count は各バッチの前に記録されるので実際の削除数のほうが多くなりうる(過少記録)。削除は TTL 方式で遅れるだけで安全(設計 9.9。README:202)。ソース削除の 3 API はどれも冪等。dbq 中の kill の後にサーバー側の dbq が走り続けるかは未確認
- Crawler への影響: 接続リセットは `IndexerUnavailable("connection_error")`(`http_client.py:236-247`)。Retrier は max_attempts=3、バックオフ約 1 秒と約 2 秒(ジッタで短くなる方向。`retry.py:52-62`、`config.py:297-301`)。合計で約 3 秒の待ちの間に Indexer が再起動しなければ、ジョブは `indexer_unavailable` で失敗する。再起動の実際の所要時間は未測定

## 設計と実装の食い違い(調査の報告)

1. delete_documents の 4,200 秒(crawler-architecture 11 章)は最悪を「600 × 6 = 3,600 秒」と書くが、実装は 1 周あたり dbq 以外に 4 回の通常呼び出しを持ち、含めると厳密な最悪は 5,760 秒
2. 開始・終了・Status 30 秒、last_seen 60 秒、register_batch 300 秒は、Indexer 内の OpenSearch 呼び出し回数との関係が記されていない(M-3 と同じ指摘)。last_seen は 1+2M 回の直列で M=500 なら約 1,001 回
3. 停止猶予の根拠が「削除バッチの完了待ち」だけで、uvicorn が処理中の HTTP リクエストを期限なしで待つ点が抜けている(README:48,202、compose のコメント)
4. README:82 の専用クライアントの再送抑止の説明に、接続エラーは最大 2 回再送される点がない(`connection.py:61-72` の docstring には書いてある)
5. ジッタの幅が違う(Indexer の削除再試行は 0.5〜1.0 倍 `executor.py:51-53`、Crawler の Retrier は短くする方向に最大 20% `retry.py:62`)。設計 4.4 は「ジッタあり」と同じ表現
6. README:46 の起動の最悪は式(2 回 × 90 = 180 秒)と整合するが、未完了ゼロの場合の呼び出し回数を明示していない
7. M-12(retry_on_timeout=True)は再確認済み。Indexer の README:81 は「接続エラー・タイムアウト・502/503/504 の再試行回数」と書いており、README とは合う(設計書側に記載がない)

## 未確認事項

- OpenSearch 1 回あたりの実際の応答時間(必要平均との比較に必要。**実測で確かめる**)
- クライアント切断時に OpenSearch の dbq タスクが継続・キャンセルされるか
- 実 uvicorn 経由で、クライアント切断後に同期ハンドラのスレッドが完走すること(README:309 も未確認)
- `close_clients` の後に、ワーカーが閉じたプールを使ったときの挙動
- Docker の restart ポリシーのバックオフ間隔
- DNS 解決が urllib3 の Timeout の対象外かどうか
- 抽出の CPU 時間の上限(README:293 の「20 MiB の巨大 HTML で約 40 秒」以外に実測なし。32 MiB バッチは未測定)
- delete_deletion_records の N が 20 件前後という前提(`results.py:257-270` からの読みで、実データでは未確認)
- 並行する再送で anyio のスレッドプール(40)が枯渇する条件
- `/healthz` と CPU 重い抽出処理の GIL 競合
