# 0002 作業プラン(20261202_review_timeout_design)

- 日付: 2026-12-05
- 入力: 0000-requirements-definition.md、0001-clarify-requirements.md(確定した要件。作業の正)、STATUS.md
- 作成: planner
- 承認状況: **未承認**(承認ポイント 1 の待ち。承認後に本行を更新する新規作業記録を残す)

## 1. 目的とゴール

GitHub Issue #13 に対応する。タイムアウト・再試行・猶予・期限・間隔・同時実行上限の仮値を、呼び出しの階層をまたいで見直して整合させる。値はローカル compose での実測と計算で確定し、設計書(版を上げる)と、値として持つ設定・連動するテストに反映する。ロジックの変更は別 Issue に切り出す。

### 完了条件(0001 の完了条件 1〜6 に C7 を加える)

- [ ] C1 棚卸し表が作業記録にある。(a) 0000 の As-Is 表の 6 項目、(b) 閉じる対象の U・HO 項目、(c) grep の結果、と照合し、漏れがないことを記録している
- [ ] C2 整合確認表の全行に結論(OK / 修正 / 別 Issue #番号)がある
- [ ] C3 確定値の表の全行に根拠の区分(実測 / 計算)がある。設計書の最新版とコード・設定の値が grep で一致する。変更した設定に対応するテストが通る(実行範囲は `.github/scripts/ci_changes.py` の表に従う)。PR の `ci-result` が成功している
- [ ] C4 対象の U・HO 項目が、閉じた状態で各文書に記録されている
- [ ] C5 確定値についてユーザーの承認を得ている
- [ ] C6 document-reviewer のレビューが済んでいる。設定・テストを変えた場合は code-reviewer(と test-reviewer)のレビューも済んでいる
- [ ] C7 task-reviewer で「指摘なし」、または Critical / Important が解消している

## 2. 確定事項・前提

### 2.1 確定事項(ユーザーが回答済み。0001)

- Q1 実測: ローカル compose で少数回だけ測る。負荷試験ツールは使わない。同時実行上限(16・4・8・4)は計算で妥当性を示す
- Q2 修正範囲: 設計書と、値として持つ設定(config.py の既定値・compose.yaml・Dockerfile の HEALTHCHECK・nginx/default.conf・web の client.ts / queryClient.ts の定数)と連動するテストまで。ロジックの変更は別 Issue にし、対応方針だけ決める
- Q3 置き場: 棚卸し表と実測結果は作業記録。確定値は正本の各文書の版を上げて反映。横断的な新規文書は作らない
- 着手時期: 全モジュール実装済みで、ユーザーが着手を指示した

### 2.2 前提

- 承認済みの再試行方針は変えない(Crawler への書き込みは自動で再送しない / 読み取りタイムアウトでは再試行しない / 再試行するステータスは 5 値)
- 結合テストのポート 9200/8000/8001 は固定のまま
- テスト用の値(Playwright の timeout、CI の retries)は棚卸しの対象外

## 3. プラン承認時にユーザーへ確認する項目(A1〜A14)

| # | 項目 | 推奨案(プランの前提) | 代替案 |
| --- | --- | --- | --- |
| A1 | 測定データ | 10,000 文書。FileSystem Connector が対応する拡張子(connector-file-system-v0.3 で確認)の数 KB のテキスト。生成スクリプトはスクラッチパッドに置きリポジトリに入れない。作り方(スクリプト全文・乱数シード)は作業記録に残す。10,000 件を 1 回クロールした所要時間も測る | 1,000 件に減らす(EP-09・EP-11 の 10,000 件の窓は見られない) |
| A2 | 試行回数 | 通常経路は各 5 回(中央値・最大値)。起動・回復と healthcheck は各 3 回。障害時の最悪挙動は各 1 回 | 回数を増やす |
| A3 | 確定値の決め方 | 「実測の最大値 × 余裕係数(目安 2 倍以上)」か、計算上の最悪時間を上回る値。係数と理由、環境条件(Docker VM の CPU・メモリ、`OPENSEARCH_HEAP_SIZE`)を記録 | 実測の最大値に固定秒数を足す |
| A4 | 測定環境 | deploy/compose を専用プロジェクト名(`-p loreley-timeout-measure`)で起動。ホスト側ポートは 9200・8000・8001・8090 以外(例 19200・18000・18090)。compose.yaml は書き換えない。終了後は `down -v`。他プロジェクトのコンテナ(Fess 等)は止めない | — |
| A5 | #41 との関係 | 測定環境は共用しない。データの作り方を記録し #41 でも再利用できるようにする | 共用する |
| A6 | #39 との関係・版番号 | どちらも相手を待たない。版を上げる起点は、設計書改訂時点の main の最新版。#39 が先にマージ済みならその版を起点にする。後からマージする側が rebase して版番号を振り直す。他文書への追従の申し送りは `api-base-design` の申し送り章に集める | #39 の完了を待つ |
| A7 | 確定値の承認 | 整合確認表と確定値の表がそろった時点(設計書の改訂前)に一括で 1 回。ただし「利用者に見える挙動が変わる値」と「別 Issue に切り出す対応方針」は個別の判断項目として目立たせる | 項目ごとに承認 |
| A8 | Issue #13 | PR に `Closes #13`。別 Issue は #13 に番号を書いて関連づける | — |
| A9 | 出典の版 | 最新版で照合・改訂。api-base-design-v0.3、admin-api-v0.4、admin-api-architecture-v0.3、ui-admin-frontend-architecture-v0.4、crawler-api-v0.5、crawler-architecture-v0.5、indexer-architecture-v0.10、system-design-v0.9 | — |
| A10 | HO-47・48 の「閉じる」範囲(新規) | HO-47・48 にはタイムアウトと無関係な確認事項(Vuetify の挙動、`%2F`、`cluster.health` の形など)が多い。タイムアウト関連の子項目(FARC-U-16、BAPI-U-6、AAA-U-6・7・10、AAPI-U-5、CAPI-U-10)だけ閉じ、HO-47・48 自体は「一部解消」に更新。他は #39・#41 の範囲のまま | HO-47・48 を全部閉じる(#39・#41 と重なる) |
| A11 | ジョブ記録の量(新規) | 測定環境に限り、`infra/opensearch/schema` の loreley-jobs の形に合わせた合成ジョブ記録(例 10,000 件)を bulk 投入し EP-01・02・09 を測る。形が合わなければ計算に切り替えて記録 | 投入せず、件数が増えた場合の負荷は計算で見積もる |
| A12 | フェーズ順序(新規) | 別 Issue の起票を承認直後・設計書改訂の前に移す(設計書・整合確認表に Issue 番号を書くため) | 改訂の後に起票(番号を後で書き足す) |
| A13 | web-ui-reviewer | 省略。web の変更は定数の値だけで画面・部品・文言を変えないため。エラーが出るまでの時間はフェーズ 4 の実測と単体テストで確認 | web の定数を変えた場合は実施 |
| A14 | ブランチと PR | `feature/13-review-timeout-design` で作業し、作業記録も同じ PR に含める | — |

## 4. 影響範囲(候補。実際の変更はフェーズ 5 の承認で決まる)

### 設計書(新版を作る。旧版は変更しない。変更がある文書だけ版を上げる)

- `docs/v0.x/system-design/api/api-base-design-v0.3.md` → v0.4: 5.6、6(死活確認)、226 行付近の Crawler 応答 60 秒、10.4 BAPI-U-6、申し送り章の HO-9・HO-47・HO-48(375〜376 行)、他文書への追従の申し送り
- `docs/v0.x/system-design/api/admin/admin-api-v0.4.md` → v0.5: 9.1 付近(1137 行)、11.4 AAPI-U-5(1389 行)
- `docs/v0.x/system-design/api/admin/admin-api-architecture-v0.3.md` → v0.4: 3.7・3.8、5.9(AAA-P-24)、6.1、8.1〜8.4、値の一覧表(823〜837 行)、12.4 AAA-U-6・7・10(975〜979 行)
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.4.md` → v0.5: 3.3(Nginx)、5.3、12.4 FARC-U-16(1191 行)
- `docs/v0.x/system-design/crawler/crawler-api-v0.5.md` → v0.6: CAPI-U-10
- `docs/v0.x/system-design/crawler/crawler-architecture-v0.5.md` → v0.6: 5 章・10 章・11 章
- `docs/v0.x/system-design/indexer/indexer-architecture-v0.10.md` → v0.11: OpenSearch のタイムアウト・再試行、削除のポーリング、HEALTHCHECK
- `docs/v0.x/system-design/system-design-v0.9.md` → v0.10: 横断的な値の記述がある場合だけ
- 版の参照を相互に更新する(CLAUDE.md は「版番号が最大が最新」の規則のため変更不要)

### 設定(値だけ変える。ロジックは変えない)

- `apps/api/src/loreley_api/config.py:93-115`(範囲の上限 `le=` も含む)、`common/concurrency.py:28-32`、`admin/services/dashboard.py:37`、`infrastructure/opensearch/connection.py:23-24`、`request_relay.py:48`
- `apps/crawler/src/loreley_crawler/config.py:259-323`、`jobs/settings.py:28-29`、`crawl/settings.py:33-34`、`scheduler/settings.py:17`、`infrastructure/opensearch/settings.py:22`、`infrastructure/indexer_client/config.py`、`jobs/locks` の HeartbeatSettings
- `apps/indexer/src/loreley_indexer/config.py:61-108`
- `apps/*/Dockerfile` の HEALTHCHECK(api:91、crawler:106、indexer:96、web:62)と説明コメント
- `apps/web/nginx/default.conf:76-81`、`apps/web/src/admin/api/client.ts:13-15`、`queries/queryClient.ts:17-18`、`queries/polling.ts:5-7`
- `deploy/compose/compose.yaml`(opensearch healthcheck 94〜103 行、stop_grace_period、猶予 60、13 行の「実機未確認」コメント)、`.env.example:47`、`README.md`

### 連動するテスト(値を変えた場合)

- `apps/api/tests/common/test_concurrency.py:52`、`tests/admin/services/test_dashboard.py:254,383`、`tests/test_config.py:123-294`
- `apps/web/src/admin/api/client.test.ts:415-416`、`queries/mutations/sendOpensearchRequest.test.ts:120`
- `tests/integration/{api,crawler}/compose.test.yaml`(start_period 180s)、同 README
- crawler・indexer の設定テスト(フェーズ 1 の grep で特定)

## 5. 実装フェーズ

各フェーズの終わりに、メインエージェントが作業記録を作成し STATUS.md を更新する。サブエージェントは作業記録と STATUS.md を書かない。

### フェーズ 1: 棚卸し(0003-inventory.md)

- 担当: 調査用サブエージェント(メインエージェントが結果を確認)
- 内容: Crawler・Indexer・api・web(client.ts・queryClient.ts・polling.ts)・nginx・compose・各 Dockerfile・IT 用 compose.test.yaml の、タイムアウト・再試行・猶予・期限・間隔・同時実行上限・プールの大きさ・healthcheck・stop_grace_period を一覧にする
- 表の列: ID(T-01…)、項目、値、単位、出典(設計書最新版の章・行)、コード・設定の場所(`path:line`)、設計書とコードの一致(一致 / 不一致 / 設計書に記載なし)、状態(仮値 / 承認済み / 導出)、関連する U・HO
- 検証(C1): (a) 0000 の As-Is 表 6 項目、(b) U・HO 項目(CAPI-U-10、BAPI-U-6、AAA-U-6・7・10、AAPI-U-5、FARC-U-16、HO-9 の U-10 部分、HO-47・48 のタイムアウト関連)、(c) `timeout|retry|retries|grace|interval|start.?period|lease|heartbeat|deadline|backoff|limit|pool` の grep(apps の tests と node_modules を除く、deploy、tests/integration の compose)と照合し、grep のコマンドと件数、載せなかった行の理由を記録
- 依存: なし

### フェーズ 2: 計算による整合確認(0004-consistency-check-by-calculation.md)

- 担当: メインエージェント
- 内容: 整合確認表(階層・関係 / 内側の最悪時間の式と値 / 外側の期限 / 判定 / 実測で確かめる項目 ID)を作る。少なくとも次の行:
  - K1 Web 読み取り(45 秒・再試行 1 回・間隔 1 秒)⊇ nginx(5・30・90)⊇ api の EP ごとの OpenSearch 読み取り(10 秒 ×(1+再試行 2)+待機)× 読み取り回数(EP-01・02・09〜12)
  - K2 Web 書き込み 90 秒・nginx `proxy_read_timeout` 90 秒(同値)⊇ api→Crawler(3+60)⊇ Crawler 受付の Store 層(30×3+待機≒93 秒 × 操作数)。CAPI-U-10・BAPI-U-6
  - K3 EP-13: probe 3 秒+1 秒=4 秒、更新間隔 30 秒、放棄スレッドが残る時間(約 6 秒)と probe 上限 8 の関係。AAA-U-10
  - K4 同時実行上限 16・4・8・4(合計 32)、既定スレッドプール 40、`/healthz` がスレッドを使わないこと、urllib3 プール(16・8・16)。AAA-U-7
  - K5 EP-15: 接続 10 秒+読み取り 10 秒、応答全体の期限がないこと。別 Issue 候補
  - K6 Crawler→Indexer: 接続 10 秒、API ごとのタイムアウト、RetryPolicy(3 回、1→2 倍、上限 30 秒、ゆらぎ 0.2)、完了待ちポーリング 5 秒・上限 30 分
  - K7 Indexer→OpenSearch: 30 秒×(1+2)、delete_by_query、retry_on_conflict、削除のポーリング・待機・試行回数
  - K8 リース・ハートビート: 再試行間隔 < 更新間隔 < リース、停止待ち ≥ 2×ハートビート要求のタイムアウト、Store 層の最悪との関係、`stalled` 判定
  - K9 受付途中の猶予 60 秒(Crawler と api が同値)と受付の最悪所要(K2)との大小。AAA-U-6
  - K10 起動順と healthcheck: OpenSearch start_period 60+10×12、indexer 120、crawler 180(回復の最悪≒93 秒×2)、api 10、web 10。depends_on の連鎖で全体が healthy になる最悪時間。起動直後に Admin View で「異常」に見える時間
  - K11 停止: stop_grace_period 30 秒と各コンポーネントの停止時間の内訳
  - K12 利用者に見える挙動: 「判定不能」「結果不明(504・`outcome_unknown`)」「503」の境界とエラー表示までの秒数
  - K13 再送してよい操作・いけない操作の区別(承認済み方針と実装の一致)
- 判定: OK / 要修正(値の変更) / 要ロジック変更(別 Issue 候補) / 実測で判断(フェーズ 4 の測定項目 ID を割り当てる)
- 検証: 全行に式・値・判定・出典がある
- 依存: フェーズ 1

### フェーズ 3: 測定環境とデータの準備(0005-prepare-measurement-env.md)

- 担当: メインエージェント(対話シェルのエイリアスを避け `/bin/rm -f`・`/bin/cp -f` を使う)
- 内容:
  1. 既存コンテナとポートを確認・記録(`docker ps`、`lsof -iTCP -sTCP:LISTEN -P` で 19200・18000・18090 が空いていること)。他プロジェクトのコンテナは止めない
  2. スクラッチパッドにシード固定のデータ生成スクリプトを作り、専用ディレクトリに 10,000 件(ファイル 0644・ディレクトリ 0755)を出力。スクリプト全文・シード・件数・合計サイズを記録
  3. スクラッチパッドに測定用 `.env`(OPENSEARCH_HOST_PORT=19200、INDEXER_HOST_PORT=18000、WEB_HOST_PORT=18090、CRAWLER_DOCUMENTS_DIR、OPENSEARCH_HEAP_SIZE=512m)を置き `--env-file` で渡す。`deploy/compose/.env` は作らない
  4. `docker compose -p loreley-timeout-measure --env-file <scratch>/.env -f deploy/compose/compose.yaml up -d --build` で起動し、全サービス healthy を確認
  5. FileSystem のデータソースを web 経由(`127.0.0.1:18090/api/admin/v1/`)で登録し 1 回クロール、所要時間を記録
  6. (A11 承認時)合成ジョブ記録を bulk 投入し件数を記録
  7. 環境条件(`docker info` の CPU・メモリ、OpenSearch バージョン、ヒープ、各イメージのビルド元コミット)を記録
- 検証: 全サービス healthy。EP-11 で 10,000 件を確認できる。EP-09 で件数を確認できる
- 依存: フェーズ 2

### フェーズ 4: 実測(0006-measurement-results.md)

- 担当: メインエージェント
- 方法: ホストからは `curl -w '%{http_code} %{time_total}'` で web 経由 `/api/admin/v1/...` を測る。Crawler は publish されていないので `docker compose -p ... exec crawler python -c '<urllib の計時>'`。スレッド数は `docker compose exec api sh -c 'ls /proc/1/task | wc -l'` で時系列に取る。時刻をすべて記録
- 通常経路(各 5 回): M1 EP-01・02・09(1 ページ目と 10,000 件の窓の境界)・10・11・12・13・14・15(小さい GET) / M2 Crawler の受付(EP-03・04・06・07・08 の書き込み、Crawler 直接) / M3 EP-13 の全 probe
- 起動・回復(各 3 回): M4 `down`(`-v` なし)→`up` で全サービス healthy までの時間 / M5 `restart crawler` から healthy まで。その間の EP-13・EP-06 の見え方 / M6 `restart indexer`・`restart api` から healthy まで
- 障害時の最悪挙動(各 1 回):
  - F1 OpenSearch を `docker pause` → EP-01: 503 までの時間。読み取りタイムアウトを再試行しないこと
  - F2 OpenSearch を `docker stop` → EP-01: 接続エラーの再試行を経て 503 までの時間
  - F3 Crawler を `docker stop` → EP-06: 503 `crawler_unreachable` までの時間
  - F4 Crawler を `docker pause` → EP-06: 504 `crawler_response_lost`(約 63 秒)。nginx(90 秒)・Web 書き込み(90 秒)より先に返ること。pause を解いた後のジョブ・ロックの状態
  - F5 Crawler を `docker pause` → EP-13: 約 4 秒で「判定不能」。放棄スレッドの数と残る時間(AAA-U-10)
  - F6 OpenSearch を一時 `pause` したまま Crawler を再起動 → 回復の最悪時間と start_period 180 秒の関係。回復中の EP-13・EP-06 の見え方
  - F7 クロール中に Indexer を `pause` → Crawler→Indexer の再試行・ポーリングの挙動とジョブの終了状態
  - F8 受付途中の猶予(`just_acquired` / `orphan`)。F4 の結果から確認できれば別に測らない
- 記録: 項目ごとに回数・各回の値・中央値・最大値・期待値(フェーズ 2)・差異・観察
- 後始末: `down -v` を実行し、`docker ps -a`・`docker volume ls` にこのプロジェクトのものが残っていないこと、pause したままのコンテナがないことを確認。生成データの削除はタスク完了時(再測定に備える)
- 検証: フェーズ 2 で「実測で判断」とした行がすべて測定済み
- 依存: フェーズ 3

### フェーズ 5: 確定値の表とユーザー承認(0007-confirmed-values-for-approval.md。承認結果は 0008 の冒頭)

- 担当: メインエージェント
- 内容: 確定値の表(ID、項目、変更前、変更後(変更なしも記載)、根拠の区分(実測 / 計算)、根拠(実測最大値×係数、または式)、変更先(設計書の章・設定の場所)、利用者に見える影響)を作り、整合確認表の結論(OK / 修正 / 別 Issue 候補)も確定させる
- 「利用者に見える挙動が変わる値」と「別 Issue に切り出す対応方針」は個別の判断項目(J1…)として表の外にも抜き出す。別 Issue 候補はタイトル・背景・対応方針・影響範囲の案を書く(例: EP-15 の応答全体の期限、Crawler の待ちの長さの上限)
- **ユーザー承認ポイント 2**(設計書の改訂前)で一括承認を取る。承認されるまでフェーズ 6 以降に進まない
- 検証(C3 前半): 全行に根拠の区分と根拠がある。整合確認表の全行に結論がある
- 依存: フェーズ 4

### フェーズ 6: 別 Issue の起票(0008-create-follow-up-issues.md)

- 担当: メインエージェント(`gh issue create`)
- 内容: 承認された別 Issue 候補を起票し、#13 にコメントで番号を書く。整合確認表の該当行に番号を書き足す(0008 に更新後の表を載せる)。不要と判断された場合は記録だけにする
- 検証(C2): 整合確認表の全行に OK / 修正 / 別 Issue #番号のいずれかがある
- 依存: フェーズ 5 の承認

### フェーズ 7: 設計書の改訂(0009-revise-design-docs.md)

- 担当: document-writer(メインエージェントが、確定値の表 0007・承認結果・別 Issue 番号・版の起点を依頼文で渡す)
- 内容: 作業ブランチを作成し比較基準のコミット SHA(改訂前の HEAD)を記録 / 起点の版を確認(main を pull し、#39 の新版がマージ済みならそれを起点にする。A6)/ 変更がある文書だけ新版を作る / 改訂履歴に「ユーザー承認済み(日付・0007)」と「導出」を分けて書く / U・HO 項目を「解消(根拠: 0006・0007)」にし結論を本文に書く(HO-47・48 は A10 のとおり一部解消)/ 相互参照の版表記を更新し、他文書への追従の申し送りを api-base-design の申し送り章に書く
- 検証: 版の表記・相互参照・ID の重複がない(grep)。確定値の表の全行が該当文書の新版に現れる(grep で突き合わせ)
- 依存: フェーズ 6

### フェーズ 8: 設定と連動テストの修正(0010-update-config-and-tests.md)

- 担当: code-implementer(数行に収まる場合はメインエージェントが直接でもよい。レビューは別エージェント)
- 内容: 4 章の設定のうち、承認された値だけを変える。値の説明コメント(Dockerfile・compose・client.ts の「約 63 秒」など)も確定値と根拠に合わせて直す。連動テストの期待値を更新する。ロジックは変えない
- 検証(ローカル。変更パスごとに `ci_changes.py` の表に従う):
  - `apps/api` → api の `uv run ruff check`・`ruff format --check`・`pytest -rs`、web の `npm run gen:api:check`、`scripts/run-api-integration-test.sh`
  - `apps/crawler` → crawler の Python 3 点、crawler と api の IT
  - `apps/indexer` → indexer の Python 3 点、全 IT
  - `apps/web` → web の `lint`・`format:check`・`build`・`test`・`gen:api:check`、E2E、api の IT
  - `deploy/compose` → 全 IT
  - IT は 3 種が排他なので順に実行。実行前に測定環境が `down -v` 済みであること、9200・8000・8001 の使用状況を確認(Fess 等が 9200 を使っていたら止めずにユーザーへ報告)
  - 横断確認: 確定値の表の各値について、設計書の新版とコード・設定の値が一致することを grep で確かめ、結果の表を作業記録に残す(C3)
- 依存: フェーズ 7(設定だけ先行してもよいが、grep での一致確認は両方そろってから)

## 6. レビューフェーズ(0011-review.md。再レビューは 0012-review-fixes.md 以降)

- 比較基準: フェーズ 7 開始時に記録したコミット SHA から作業ブランチの HEAD までの差分
- 渡す文脈: 0000、0001、0002、0006(実測)、0007(確定値と承認結果)、0008(別 Issue)
- 担当(並列):
  - document-reviewer: 新版の設計書すべて。確定値の表との一致、改訂履歴、U・HO の状態、相互参照、旧版を変えていないこと
  - code-reviewer: 変更した設定(config.py・concurrency.py・dashboard.py・Dockerfile・nginx・compose・web の定数)とコメント。設定を変えない場合だけ省略可(理由を記録)
  - test-reviewer: 連動テストの変更。テストを変えない場合だけ省略可(理由を記録)。変異確認の間は IT・E2E を回さない
  - web-ui-reviewer: 省略(A13)
- 指摘への対応: Critical / Important は修正し同じレビュアーで再レビュー。Suggestion / Nitpick は対応可否を判断し理由を記録。すべてのレビューが「指摘なし」または Critical / Important 解消済みになるまで完了にしない

## 7. PR と CI(0013-pr-and-ci.md)

- 担当: メインエージェント
- 内容: 作業記録を含めて push し PR を作る。本文に `Closes #13`、別 Issue の番号、確定値の表の要約、ローカル検証結果を書く。`ci-result` の成功を確認する。失敗したら README の「CI」の手順でログと成果物から原因を調べ修正(内容によっては 6 章に戻る)。マージはユーザーが行う
- 検証(C3 後半): `ci-result` が成功

## 8. タスクレビューフェーズ(0014-task-review.md)

- 実施する。理由: 実装フェーズが複数あり複数セッションにまたがる見込みがあり、完了条件 C1〜C6 との突き合わせが必要なため
- 実行順: 6 章のレビュー完了と 7 章の作業記録作成の後(CI 待ちと並行してよい)
- 渡す文脈: `agent_tasks/20261202_review_timeout_design/` 配下すべて、PR 番号
- 指摘への対応: Critical / Important は該当フェーズに差し戻して修正し再レビュー。「指摘なし」または解消済みになるまで完了にしない
- 完了時: 0015-complete.md を作成し STATUS.md を done にする。スクラッチパッドの生成データを削除する

## 9. テスト方針

- 値の妥当性: フェーズ 2 の計算とフェーズ 4 の実測(通常 5 回、起動 3 回、障害 1 回)
- 設定の変更: 既存の単体テスト・IT・E2E を `ci_changes.py` の表に従う範囲で実行。ロジックを変えないので新規テストは足さない。値を固定しているテストは期待値を更新
- 設計書とコードの一致: 確定値の表を基準に grep で突き合わせる

## 10. リスクと対策

| リスク | 対策 |
| --- | --- |
| ポート衝突(9200 を Fess 等が使用) | 測定環境は 19200・18000・18090。IT の前にポート使用状況と測定環境の down 済みを確認。他プロジェクトのコンテナは止めず、衝突したらユーザーに報告 |
| 測定環境の後始末漏れ | フェーズ 4 末尾で `down -v`、`docker ps -a`・`docker volume ls` で確認・記録。中断時は STATUS.md に環境が残っていることを書く |
| Mac の Docker VM の実測が本番を代表しない | 余裕係数(A3)と計算上の最悪時間の大きい方を採用し、環境条件を記録 |
| スクラッチパッドが消える | 生成スクリプトはシード固定で全文を作業記録に残す |
| #39 との版番号衝突 | 改訂直前に main を pull して起点を決める(A6)。後からマージする側が rebase。PR 本文に起点の版を書く |
| 値の変更では直らない不整合 | 別 Issue 候補としてフェーズ 5 で判断を仰ぐ。このタスクではロジックを変えない |
| 障害注入で測定環境のデータが壊れる | 測定専用なので許容。必要なら `down -v` してフェーズ 3 からやり直す |
| test-reviewer の変異確認と Docker ビルド・IT の競合 | 変異確認の間は IT・E2E を回さない |
| ロールバック | 設計書は新版追加なので PR を閉じれば戻る。設定は PR の revert で戻せる |

## 11. 作業記録の分割案

0003-inventory / 0004-consistency-check-by-calculation / 0005-prepare-measurement-env / 0006-measurement-results / 0007-confirmed-values-for-approval / 0008-create-follow-up-issues(承認結果も冒頭に記載)/ 0009-revise-design-docs / 0010-update-config-and-tests / 0011-review(以降 0012-review-fixes)/ 0013-pr-and-ci / 0014-task-review / 0015-complete。番号は実際の作成順で振り直してよい。

## 12. ユーザー承認ポイント

1. このプランと 3 章の A1〜A14(承認ポイント 1)
2. 確定値の表と別 Issue の方針(フェーズ 5)
3. PR のマージ(ユーザーが行う)

## 13. 未解決事項

- 別 Issue にするものの具体的な範囲はフェーズ 5 の結果で決まる
- 版を上げる文書の最終的な一覧はフェーズ 5 の承認で決まる
- A1〜A14 はユーザー未確認
