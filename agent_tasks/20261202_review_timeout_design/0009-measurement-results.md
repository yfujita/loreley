# 0009 実測の結果(フェーズ 4)

- 日付: 2026-12-05(ログの時刻は UTC。JST は +9 時間)
- 担当: メインエージェント
- 環境: 0008 のとおり(コミット 5f15695 のイメージ、Docker VM は CPU 2・メモリ約 3.8 GiB、OpenSearch 3.9.0、ヒープ 512m、プロジェクト名 `loreley-timeout-measure`)
- 方法: ホストから web(`127.0.0.1:18090/api/admin/v1`)経由で `curl -w '%{http_code} %{time_total}'`。Crawler・Indexer の所要は各コンテナのアクセスログ。障害は `docker pause` / `stop` / `restart` で起こし、必ず戻した。生ログと計測スクリプトはスクラッチパッド(`/private/tmp/claude-501/s/668456636000/scratchpad/measure/` と `tools/`)
- 後始末: 測定後に `down -v` を実行し、`docker ps -a`・`docker volume ls`・`docker network ls` に `loreley-timeout-measure` が残っていないこと、19200・18000・18090 が空いていることを確認した。他プロジェクトのコンテナは稼働しておらず、止めていない
- 注意: **1 台の開発用 Mac の Docker VM での測定**。各項目は 5 回(起動・回復は 3 回、障害は 1 回)。統計的な保証ではなく、通常時の桁を確かめるもの。確定値には余裕係数を掛ける(0003 の A3)

## 1. 通常経路(M1・M2・M3)

### M1 読み取り EP(各 5 回、中央値 / 最大。ミリ秒。すべて 200)

| 状態 | EP-01 | EP-02 | EP-09 p1 | EP-09 p100×100(窓 10,000) | EP-10 | EP-11 | EP-12 | EP-13 | EP-14 | EP-15 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 基準(ジョブ 1 件、文書 10,000) | 32 / 85 | 36 / 45 | 21 / 23 | — | 31 / 33 | 30 / 35 | 37 / 129 | 26 / 37 | 12 / 15 | 15 / 18 |
| ジョブ記録 10,001 件(A11) | 32 / 87 | 36 / 39 | 27 / 36 | 55 / 85 | 30 / 33 | — | — | 27 / 35 | — | — |
| **クロール実行中**(10,000 件の再クロール) | 154 / **907** | 71 / 184 | — | 212 / 250 | 56 / 84 | — | 80 / **672** | 32 / 52 | — | — |

- 窓の外(ページ 101×100)は 400 を 9 ms で返す(検証のみ)
- 最大は EP-01 のクロール中 907 ms。Web の読み取り 45 秒に対して約 50 倍の余裕。EP-02(最大 8 回の直列読み取り)の最大は 184 ms
- A11 の合成ジョブ記録: `loreley-jobs` に 10,000 件を bulk 投入(エラーなし、2.2 秒)。投入後も EP-01・02・09・10 は基準とほぼ同じ

### M2 書き込み EP の受付(各 5 回、各回の値。ミリ秒)

| EP | 値(web 経由) | 最大 | Crawler 側のハンドラ(アクセスログ) |
| --- | --- | --- | --- |
| EP-03 登録(201) | 48, 30, 27, 26, 23 | 48 | 9.6〜21.5 ms |
| EP-04 更新(200) | 24, 24, 25, 17, 25 | 25 | — |
| EP-05 ソース削除ジョブの起動(202) | 39, 43, 36, 41, 83 | 83 | — |
| EP-06 クロール起動(202) | 38, 43, 41, 40, 45 | 45 | 56.5〜74.5 ms |
| EP-07 取消(202) | 22, 30, 33, 64, 25 | 64 | — |
| EP-08 ロック解放(ロックなし 200) | 20, 21, 23, 15, 21 | 23 | 2.8〜5.7 ms |

- 書き込みの受付は、通常は 100 ms 未満。api の応答タイムアウト 60 秒に対して 700 倍以上の余裕
- 実行中のロック(409 `lock_held` / `lock_in_use`)の応答は EP-06 が 44〜60 ms、EP-08 が 29 ms
- EP-04 は初回に本文へ `source_id`・`connector_type` を入れて 400(`unknown_field`)になった。本文の誤りで、設計どおりの検証(測定の手違い。やり直して 200)

### M3 EP-13 全 probe

- 通常時: 20〜52 ms(クロール中も同程度)。Crawler・OpenSearch の `pause` 時は F1・F5 のとおり約 3.0 秒

## 2. Indexer API の所要時間(M7)・OpenSearch の 1 回あたり(M8)

10,000 文書の初回クロール(235.5 秒、succeeded)の Indexer アクセスログ:

| API | 件数 | 中央値 | p95 | 最大 | 外側(Crawler)のタイムアウト | 外側 ÷ 最大 |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /crawls/start` | 1 | 132 ms | — | 132 ms | 30 秒 | 約 227 |
| `POST /sources/{id}/documents:batch`(20 件) | 500 | 225 ms | 376 ms | 618 ms | 300 秒 | 約 485 |
| `POST /sources/{id}/last-seen`(500 件) | 20 | 1,923 ms | 3,642 ms | 4,728 ms | 60 秒 | **約 12.7** |
| `POST /crawls/{id}/finish` | 1 | 20 ms | — | 20 ms | 30 秒 | 約 1,500 |
| `GET /crawls/{id}` | 2 | 33 ms | — | 61.5 ms | 30 秒 | 約 490 |
| `GET /healthz` | 18 | 5.7 ms | 11.9 ms | 13.1 ms | — | — |

- **M8 導出**: OpenSearch の 1 回あたり(通常クライアント)は、`last-seen` が 1.9〜4.7 ms(≈1,001 回で 1.9〜4.7 秒)、`documents:batch` が約 3.7 ms(≈61 回で 225 ms)、EP-02 が最大約 9 ms(4〜8 回で 36 ms)。通常の 1 回は数 ms。観測した 1 EP の最大は EP-01 の 907 ms(クロール中)、EP-12 の 672 ms
- 0007 K6 の必要平均(`last-seen` で約 60 ms)に対し、実測は約 4.7 ms(**約 12.7 倍の余裕**)。`register_documents` の必要平均 4.9 秒に対し約 3.7 ms
- クロール全体: 10,000 件で 235.5 秒(20 件ずつ 500 バッチ + `last-seen` 20 チャンク)。F7 の再クロール(差分なし)も 318 秒(Indexer の 100 秒停止を含む)

## 3. 起動・回復・停止(M4・M5・M6・M9)

### M4 全体の `down`(ボリュームは消さない)→ `up -d`(3 回)

| 回 | down | opensearch | indexer | api | crawler | web | 全 healthy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 3.4 s | 83.0 s | 83.3 s | 83.9 s | 98.6 s | 97.8 s | 98.6 s |
| 2 | 3.0 s | 73.9 s | 74.1 s | 74.7 s | 89.4 s | 88.6 s | 89.4 s |
| 3 | 3.1 s | 82.9 s | 83.2 s | 83.8 s | 98.5 s | 97.7 s | 98.5 s |

- `up -d` のコマンドは依存先が healthy になるまで返らない(約 74〜83 秒)
- OpenSearch の起動(JVM)が支配的で 74〜83 秒。**OpenSearch の healthcheck の許容(start_period 60 + 10 秒 × 12 = 最大 180 秒)の約 2.2〜2.4 倍の余裕**。ただし 0008 の README の記述(1〜2 分、1 回 unhealthy を観測)と合わせると、余裕は倍程度
- Crawler と web は、依存先の healthy から約 15 秒遅れる(healthcheck の `interval` 15 秒。次の確認で healthy になる)。つまり **Docker 上の healthy は、実際に受け付けられるようになってから最大 15 秒遅れる**
- Crawler の起動時の回復(何もない最小構成): ログの `startup recovery finished` は起動の約 0.1 秒後。実際に書き込みを受け付けたのは再起動の約 3 秒後(M5)

### M5 Crawler の `docker restart`(3 回)

- コマンドは 1.3〜1.6 秒で返る(停止 + 起動)
- ダッシュボードで Crawler が `abnormal` だった時間: 約 2.2 → 5.4〜6.6 秒の間(約 3〜4 秒)
- EP-06: 再起動の直後(+0.3 秒、+1.6〜1.7 秒)は **503 `crawler_unreachable`(12〜23 ms)**。+2.9〜3.1 秒後に 202 で受付。その後は同じソースが実行中のため 409 `lock_held`(32〜59 ms)
- Docker の healthy 表示は 16.1〜16.3 秒後(healthcheck 間隔 15 秒に依存)

### M6 Indexer・api の `docker restart`(各 3 回)

- Indexer: コマンド 1.4〜1.5 秒。ダッシュボードで `abnormal` の時間は約 3.2〜3.7 秒。healthy 表示は 15.7〜15.9 秒後
- api: コマンド 1.3〜1.8 秒。web 経由の `/dashboard` が 502 だったのは約 2.1〜5.4 秒の間(約 3 秒)。healthy 表示は 15.7〜17.1 秒後

### M9 `docker stop`

| 対象 | 状況 | 所要 |
| --- | --- | --- |
| indexer | クロール実行中 | 1.5 秒 |
| crawler | クロール実行中(running ジョブあり) | 6.1 秒(`exit=0`。`stop_grace_period` 30 秒の内側) |
| opensearch | アイドル | 1.4 秒 |
| crawler・indexer・api | アイドルでの `restart`(停止 + 起動) | 1.3〜1.8 秒 |

- Crawler の停止中: ジョブは api から `running`・`stalled=false` のまま(リース 300 秒が切れるまで)。EP-06 は 18 ms で 503 `crawler_unreachable`。再起動の回復で `failed_jobs=1 deleted_locks=1` となり、ジョブは `failed(crawler_restart)`

## 4. 障害時の挙動(F1〜F9)

### F1 OpenSearch を `docker pause`(読み取りタイムアウト型)

| EP | 結果 | 時間 |
| --- | --- | --- |
| EP-01 `/sources`、EP-09 `/jobs`、EP-02 `/sources/src1`、EP-12 `/opensearch/cluster` | 503 `unavailable`(`retryable: true`) | **10.008 / 10.014 / 10.009 / 10.012 秒** |
| EP-15 POST `/opensearch/request` | 503 `unavailable` | 10.018 秒 |
| EP-13 `/dashboard` | 200。`opensearch=undetermined(timeout)`、他は正常 | **3.025 秒** |

- **読み取りタイムアウトは再試行されない**(10 秒ちょうどで 503。0007 の期待 10 秒と一致)
- api のスレッド数: 測定前 2 → 5(以降 +3 秒でも 5)。放棄スレッドの積み上がりなし

### F2 OpenSearch を `docker stop`(接続拒否型。名前解決も失敗)

- 読み取り EP(EP-01・09・02・12): 503 を 31〜106 ms で返す
- EP-13: 200 を 32 ms で返す。`opensearch=abnormal(name_not_resolved)`
- EP-06・EP-03: **503 `crawler_unavailable` を 2.945 / 2.944 秒で返す**(Crawler の Retrier の待ち 1 + 2 秒)
- OpenSearch の `start` → healthy: 62.6 秒。その間、indexer・crawler・api は再起動せず(`restarts=0`)、復旧後も healthy
- 接続タイムアウト型(SYN を落とす障害)は、Docker だけでは再現できないため**測っていない**(計算のみ。0007)

### F3 Crawler を `docker stop`

- EP-06: 503 `crawler_unreachable`(18 ms)。ダッシュボードの Crawler は `abnormal`

### F4 Crawler を `docker pause`(応答喪失型)

- EP-06(p1): **504 `crawler_response_lost`(`outcome_unknown: true`)を 60.006 秒で返す**(接続は成立するので 3 秒の接続待ちは含まれない)。web・nginx(90 秒)の手前で JSON の 504 が返る
- `unpause` の後、Crawler がその要求を処理し、**ジョブが作られた**(ジョブ総数 10,028 → 10,029、p1 の新しいジョブの `queued_at` は unpause の時刻 22:46:56.328Z)。つまり結果不明の 504 は実際には成功だった

### F5 Crawler を `docker pause`(EP-13)

- EP-13: 200 を **3.012 / 3.016 / 3.020 秒**で返す。`crawler=undetermined(timeout)`、他は正常
- api のスレッド数: 2 → 5(+8 秒後も 5)。放棄スレッドは見えない(probe は 3 秒で自分のタイムアウトに達し、期限 4 秒の内側で終わった)

### K2 実測: OpenSearch を `pause` したまま EP-06(受付が OpenSearch の停滞に遭う)

- OpenSearch を `pause` → EP-06 を送信 → **504 `crawler_response_lost` を 59.954 秒で返す**。60 秒後に `unpause`
- Crawler の受付は **60.338 秒**(アクセスログ `POST .../crawl-jobs 202 60338.0ms`)で完了し、`unpause` の直後(22:48:19.665)にジョブが作られた。つまり api が諦めた(60 秒)直後に Crawler が受付を終えた。**結果不明の 504 が実は成功**
- 停滞が 60 秒を超えると api は常に 504(結果不明)を返す。受付の最悪は 465 秒(0007 K2)の理論値だが、60 秒の停滞でも 504 になる

### F6 OpenSearch を `pause` したまま Crawler を `restart`

- 起動時の回復が OpenSearch の停滞で失敗し(`StoreUnavailableError: connection_timeout`、`refresh_index`)、**約 90〜100 秒ごとにプロセスが終了して Docker が再起動する**ことを繰り返した(再起動回数: t+90 秒で 1、約 190 秒で 2、約 295 秒で 3)。5 分間 `healthy` にならず、ダッシュボードの Crawler は `abnormal` のまま
- 最初の操作が尽きる時間は約 93 秒(= 30 秒 × 3 + 待ち。0007 の見積もりと一致)。`start_period` 180 秒は、この失敗周期(約 93 秒)より長いので、回復が失敗する間は unhealthy にも healthy にもならない(`starting` のまま)
- OpenSearch を `unpause` した直後(23:01:50)、回復は 1 秒以内に完了(`failed_jobs=0 deleted_locks=0`)

### F7 クロール中に Indexer を 100 秒 `pause`

- クロールは **succeeded**。所要 318.1 秒(基準 235.5 秒)
- Indexer のログに `POST /sources/{id}/last-seen 200 106835.2ms`。Crawler の `last-seen` のタイムアウト(60 秒)を超えたので Crawler は再送したが、元のリクエストは Indexer で完走し、再送は排他で待って成功した(0006 の予想どおり)
- 100 秒の停止は `last-seen`(Crawler の 3 回 × 60 秒 + 待ち = 183 秒)の範囲内で耐えた。**範囲外(183 秒を超える停止)の挙動は測っていない**

### F9 クロール中の Indexer の再起動・停止(ジョブへの影響)

| 操作 | 結果 |
| --- | --- |
| `docker restart indexer`(クロール開始の約 20 秒後) | ジョブは **約 3〜5 秒後に `failed(indexer_unavailable)`**(再起動の開始 22:36:49 → ジョブの終了 22:36:53.959)。Indexer が healthy 表示になったのは約 15 秒後 |
| `docker stop indexer`(クロール中) | ジョブは約 3 秒後に `failed(indexer_unavailable)`(22:42:55.406)。停止に 1.5 秒 |

- **Crawler の Indexer 呼び出しの再試行の待ち合計(1 + 2 = 約 3 秒)は、Indexer の再起動(停止〜受付再開で約 4〜5 秒)より短い**。クロール中に Indexer を再起動すると、ジョブが失敗する。0007 K7 の懸念が実機で確認された

## 5. 0007 の期待値との突き合わせ

| K | 0007 の期待・判定 | 実測 | 差異・結論 |
| --- | --- | --- | --- |
| K1 Web 読み取り 45 秒 ⊇ api の複数読み取り | 通常時成立(必要平均 EP-02 5.6 秒 等) | EP-02 36 ms(最大 184 ms)、EP-01 クロール中でも最大 907 ms。OpenSearch 1 回は数 ms | **余裕 約 50 倍以上**。OpenSearch 停滞時は 10.0 秒で 503(再試行なし) |
| K2 api 63 秒 ⊇ Crawler 受付 | 構造保証なし。通常時成立 | 通常 20〜83 ms。OpenSearch が 60 秒停滞すると 504(59.95 秒)で、直後に受付は成功(60.3 秒) | 通常時の余裕 700 倍以上。停滞時は結果不明の 504(設計どおり)。**60 秒の停滞で 504 になる**(L1 の根拠) |
| K3 EP-13 期限 4 秒 | OK | 停滞時 3.0 秒で「判定不能」。スレッド 5 のまま | OK。放棄スレッドが期限後に残る状況は再現できなかった(probe が 3 秒で終わるため。AAA-U-10 は「通常は残らない」と閉じ、6 秒の最悪は理論値) |
| K4 同時実行 32 ≦ 40 | OK(計算) | 実測の同時数はごく小さい(スレッド 5) | OK(負荷試験はしていない = Q1 の決定) |
| K6 `last-seen` の必要平均 約 60 ms | 実測で判断 | 約 4.7 ms | 約 12.7 倍の余裕。V3(チャンク・タイムアウトの変更)は**不要** |
| K6 `delete_documents` 4,200 秒 | 要修正(値)候補 | `delete_by_query` は 10,000 件で 1.49 秒、ジョブ全体 6 秒 | 実用上の余裕は桁違い。V2 は値を上げる必要なし。**設計書の「600 × 6 = 3,600」の根拠だけ訂正**(dbq 以外の通常呼び出し 24 回を含めた厳密な最悪 5,760 秒)すれば足りる |
| K7 Indexer の 30 秒 × 3(= 90 秒) | 外側 30 秒を超える | 通常は数 ms。再起動では Crawler の再試行が先に尽きる(F9) | 構造の逆転は設計上のもの。**実害は F9(再起動でジョブが失敗)** |
| K9 猶予 60 秒 vs 受付の窓 | 要修正(値)候補 | 通常の受付は 30〜80 ms。OpenSearch 停滞の再現は K2 のみ(60 秒の停滞で受付は 60.3 秒) | 60 秒の停滞で窓が猶予に達する。窓内でロックが `orphan` に見えるかは、停滞中は EP-02 が 503 になり観察できなかった |
| K10 起動・start-period | 実測で判断 | OpenSearch 74〜83 秒(許容 180 秒)、全体 89〜99 秒。Crawler の回復は最小構成で ms | OpenSearch の余裕は約 2.2 倍。Crawler・indexer の start-period は通常時に十分(F6 のように OpenSearch が停滞すると回復は約 93 秒で失敗して再起動を繰り返す) |
| K11 停止 30 秒 | OK | crawler 6.1 秒(クロール中)、indexer 1.5 秒、他 1.3〜1.8 秒(restart) | OK。長い HTTP リクエスト中の Indexer 停止は測っていない(最長の `last-seen` でも 4.7 秒) |
| K12 利用者に見える挙動 | 通常時成立 | 読み取り 503 は 10.0 秒(停滞)/ 0.03〜0.1 秒(停止)。書き込み 504 は 60.0 秒、503 は 2.9 秒または 18 ms。EP-13 は 3.0 秒 | 設計どおり。**接続タイムアウト型(最大約 61 秒)は再現できず未測定** |

## 6. 測れなかったもの・限界

- 接続タイムアウト型の障害(SYN を落とす)。Docker の `pause`/`stop` では再現できない(`stop` は名前解決の失敗、`pause` は接続成立後の無応答)。0007 の計算値(読み取りで最大 30 秒 × N)は未検証
- DNS の遅延(Docker の内部 DNS は停止したコンテナを即座に解決失敗にした。`name_not_resolved`)。urllib3 の Timeout 対象外の名前解決の長さは、この環境では再現しなかった
- EP-05 の `rerun_of` の最大約 83 秒(事前読み取り 2 回 + Crawler)。OpenSearch の遅延を細かく作れないため未測定(計算のみ)
- 受付の窓の途中でロックが `orphan` に見える時間(K9)。停滞中は EP-02 も 503 になる
- ジョブ削除ワーカー(`crawl_runs/deletion`)の 1 サイクル(0006 の式 14 + P + 3⌈T/100⌉ + 2T)の実測。10,000 件のデータソース削除(M10)は別経路(discard → delete_documents)で 6 秒だった
- Indexer の 183 秒を超える停止、長い HTTP リクエストの最中の `docker stop`(Indexer の `last-seen` は最長 4.7 秒で、30 秒を超える処理は再現しなかった)
- Web のブラウザ側のタイムアウト(45 秒・90 秒)。curl で api・nginx の応答時間を測ったもので、ブラウザの fetch の挙動は測っていない(単体テストが固定値を検査している)
- 並行する複数ユーザーの負荷(負荷試験は Q1 の決定で対象外)

## 7. 未対応事項・次のアクション

- フェーズ 5: 確定値の表(0010 の想定)を作り、ユーザーの承認を得る。判断項目 J の候補は下記
- 0007 の判定の更新(実測を踏まえた暫定結論):
  - V3(`last-seen` のチャンク・タイムアウト)は**不要**(余裕 約 12.7 倍)
  - V2(`delete_documents` 4,200 秒)は**値の変更は不要**。設計書の根拠(「600 × 6」)の訂正だけ
  - V4(Web の読み取り 45 秒)は**変更しない方向**(余裕 約 50 倍以上、停滞時は api が 10 秒で 503 を返す)
  - **新規**(F9): Crawler の Indexer 呼び出しの再試行が Indexer の再起動(約 4〜5 秒)を耐えられない。値の候補: Crawler の `retry_*` を伸ばす(ただし Store 層と共通で、Store の最悪が延びる)。Indexer 向けだけ別の設定にする場合はロジック変更(別 Issue)
  - V1(猶予 60 秒)は、実機で受付の窓の再現ができなかったため、計算(約 216 秒)にもとづく判断をユーザーに委ねる
  - V6(start-period)は現状で通常時に十分。変更の必要は薄い(opensearch は余裕 約 2.2 倍)
