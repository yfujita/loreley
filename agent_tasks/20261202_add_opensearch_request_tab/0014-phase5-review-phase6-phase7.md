# 0014 Web コードレビュー・フェーズ 6(結合テストと実機確認)・フェーズ 7(設計書への反映)

実施日: 2026-12-03 / 比較基準 SHA: 6d39d7a。コミットはしていない。

## 1. Web のコードレビュー(code-reviewer)

判定「可」。Critical・Important なし。UI 仕様・設計(E 6.8・7.8・8 章、F 3.x)との一致、安全性(`v-html` なし、`method` は生成型・`REQUEST_METHODS`・VSelect の 3 か所で `'GET'|'HEAD'` に限られ他の値を送る経路なし、クライアントのパス検証はサーバーの `common/request_path.py` と等価、入力と結果は URL・ストレージに載らない)、整形(2^53 超の数値・エスケープ・空・非 JSON・切り詰め本文。50 万段のネストは 261 ms で打ち切り、約 500 KB の通常 JSON は 88 ms)、状態管理(二重送信は同期フラグとパネルのガードで防止、結果は自前の ref、`enabled` ラッチ)、エラーの写像、`CountTabs` の再利用(X1 は常に `count` を渡すので挙動不変)、a11y を確認。

Suggestion 3 件とメインエージェントの判断(ユーザー未確認):
1. 整形ガード(8 MiB。UTF-16 のコード単位)を超えると理由を出さず整形しない → **設計書に明記して受け入れる**(UI 仕様にない文言を足さない)。コメントの単位を「文字数(UTF-16)」に直す(実装側の修正待ち)。
2. 幅 600px 未満でフォームの padding・gap・補足文の padding が 16px のまま(仕様とモックは 12px、実行ボタン行は縦積み・全幅) → web-ui-reviewer の確認後に、指摘とまとめて実装を直す(見た目のみ)。
3. 2 MiB 超の本文は web の nginx(`client_max_body_size 2m`)の HTML 413 になり、`invalid_response` として「接続できなかった」文言が出る(1〜2 MiB は api の `details` なしの 400 で正しい要約が出る) → **受け入れて E 6.8 に明記**(設計の既知の制約。MVP では稀で、特別な写像は要件外の機能になるため)。
Nitpick: `previousSnapshot` の改名(`shownSnapshot` など)、`clearErrors` の早期 return、`formatAttemptNote` の共通化、`ResponseStatusTag` のスタイル共通化。前 2 つは web-ui-reviewer 後の修正にまとめ、後 2 つは影響小のため見送り。

## 2. フェーズ 6: 結合テストと実機確認(code-implementer)

変更(すべて `tests/integration/api/` 配下。`apps/api/src`・`apps/web`・`docs/` は未変更):
- 新規 `test_70_opensearch_request.py`(AIT-70〜78、13 テスト)
- `support.py`: `AdminApi.opensearch_request`(EP-15。本文は検証せず送る)、`OpenSearchProbe` に読み取り専用の `search_with_body`・`index_exists`(HEAD)・`total_flushes`(`_all/_stats/flush`)を追加。冒頭の「14 エンドポイント」を 15 に
- `README.md`: 目的に EP-15、シナリオ一覧に AIT-70〜78、テスト数 39

新規テスト: AIT-70(`GET /`・`/_cluster/health`)、AIT-71(HEAD の 200/404、body 空)、AIT-72(`_cat` の `text/plain`、存在しないパスの 404、不正な検索本文の 400 が `status` に入る)、AIT-73(本文つき `_search` が OpenSearch の直接検索と一致)、AIT-74(NDJSON の `_msearch`)、AIT-75(POST・PUT・DELETE・小文字 get が 400 `invalid_request`/method/unsupported。索引が作られない・消えないことを直接 HEAD で確認)、AIT-76(`//host`・`@host`・改行・DEL が path/format、HEAD+本文が body/exclusive)、AIT-77(1 MiB 超の切り詰め)、AIT-78(副作用のある GET と読める範囲)。

実機確認(OpenSearch 3.9.0):
- **NDJSON(AAPI-U-13)**: `Content-Type: application/json` 固定のまま `GET /_msearch`・`GET /{index}/_msearch` の本文に NDJSON を送ると受け付けられた(200、`responses` 2 件)。ヘッダー行が `{}` でも通る。**最後の改行がないと OpenSearch が 400**(「The msearch request must be terminated by a newline [\n]」)。EP-15 は本文を変えないので利用者が末尾の改行を付ける。`GET /_bulk` は OpenSearch の 405(PUT・POST のみ)が `status=405` で返る。→ 「NDJSON は送れる。末尾の改行が要る」と設計書に書き、UI ヘルプには足さない(OpenSearch のエラーが画面に出るため。メインエージェントの判断)。
- **`GET /_flush`(AAPI-U-14)**: 受け付けられ(200、`_shards` total 6/successful 6)、副作用が実際に起きた(全索引の flush 累計が 6 → 12、refresh 累計が 115 → 122)。
- **`/_refresh`・scroll(P1)**: `GET /_refresh`・`GET /loreley-jobs/_refresh` は 200。`GET /loreley-jobs/_search?scroll=1m` は 200 で `_scroll_id` が返り、スクロールコンテキストが残る(`open_contexts=1`、保持期限 1 分で消える)。
- **1 MiB 超**: 標準の読み取り API はどれも 1 MiB 未満(最大 86 KB)。副作用のない `GET /_analyze`(30 万文字、`explain=true`)で応答約 1.5 MB → `truncated=true`、`body` がちょうど 1,048,576 バイト。
- **読める範囲**: 任意パスの GET が 200 で読めた: `/_nodes`・`/_nodes/stats`・`/_cluster/state`・`/_cluster/stats`・`/_cluster/settings`(`include_defaults=true` も)・`/_snapshot`・`/_snapshot/_all`・`/_mapping`・`/_stats`・`/_settings`・`/_tasks`・`/_remote/info`・`/_nodes/hot_threads`・`/_cat/*`。`/_cat/snapshots` はリポジトリ未指定のため OpenSearch が `status=400`(EP-15 は 200)。
- api の不具合は見つからなかった。EP-15 の挙動は設計書(7.2)・アーキテクチャ(2.3 (6)・3.8)と一致。

検証: 実装者の報告は `scripts/run-api-integration-test.sh`(全シナリオ、`--keep` なし)が 39 passed・終了コード 0(7 分 44 秒)。**メインエージェントが再実行して確認**: 事前に別プロジェクトのコンテナ・ポート 9200/8000/8001/8080/8090 の競合なしを確認し、`scripts/run-api-integration-test.sh` を実行 → **39 passed in 455.71s、exit=0**。実行後、loreley-it のコンテナ 0 件・ボリューム 0 件・排他ロックと `tests/integration/api/data` なしを確認。

未対応(見送り): EP-15 の 503(OpenSearch 停止中)の結合テスト(AIT-92 に足すのは要件外のため見送り)。AIT-78 の scroll コンテキストはテスト側で閉じない(DELETE は送れない。1 分で自動的に消える)。

## 3. フェーズ 7: 設計書への実装結果の反映(document-writer)

docs のみを編集(`apps/`・`tests/`・`agent_tasks/`・旧版は未変更、新規 `-K-` なし。各文書の改訂履歴に「実装結果の反映」を追加し、実装・実機・実ブラウザで確認した事項は「実装で確定」「確認済み」、ユーザーの確認ではないことは明記)。
- B admin-api-v0.3.md(版の行「EP-15 実装済み」、1.4・11.8 の「作業版」を実装後の表現に、2.3・2.10・7.2、11.3・11.4(AAPI-U-13・14 確認済み、U-15 一部確認済み。`%2e%2e` が除去されない点は code-reviewer 指摘が出典でテスト未確認))
- C admin-api-architecture-v0.3.md(2.3 (6)、3.8、8、9、11(行 8・17)、12.1、12.3〜12.5。AAA-U-11〜15 確認済み。AAA-U-7(応答全体の期限の要否)は実装後も未確認・未決として残す)
- D admin-api-module-structure-v0.2.md(3、4.8 (4)、5.10、R5、R8 (f)、7.1〜7.3、8.3・8.4・8.6。AAM-U-10・11 確認済み)
- A api-base-design-v0.2.md(HO-39「対応済み」、HO-69「一部対応」のまま=残りは PD・SD の追従(別タスク)、2.3、BAPI-P-25、BAPI-U-7・U-8。権限を絞った環境での 403 は未検証と明記)
- 機能設計 ui-admin-functions-v0.3.md(3.7 の `_flush` 実機確認済み)
- E ui-admin-frontend-architecture-v0.4.md(5.2 の生成名確定、6.8 の `describeError` 文脈 `sendOpensearchRequest` と 2 MiB 超の既知の制約、7.8 の整形ガード、FARC-U-27・28・29 確認済み・確定。FARC-U-29 のうち web-ui-reviewer の確認は「未実施」、FARC-P-52 の区分欄に「メインエージェントの判断(ユーザー未確認)」を記載)
- F ui-admin-frontend-module-structure-v0.4.md(3.3〜3.9、4.x、7、8.3・8.4。FMOD-U-14・15 確定・確認済み)
- UI 仕様 opensearch-v0.2.md に「9. 実装後に確認した事実」を新設(NDJSON、副作用のある GET、1 MiB 超、整形ガード、2 MiB 超の制約、3 章「要実機確認」の結果。設計判断・文言・モックは不変)、admin-view-v0.2.md は 9 章への参照 1 文のみ
- 結合テスト結果 docs/v0.x/test-results/admin-api-integration.md: 版を持たず再実行を節として追記する運用のため新版は作らず、11 章(11.1〜11.5)を追記(AIT-70〜78 の結果、テストが検査していない実機の観測、未検証事項)
- 検証: 10 ファイルの表の列数を機械チェック(不整合 0)。EP-15 まわりの「未実装」「見込み」「実装時に確認」の取り残しを grep で直した。

### 設計と実コードの食い違い(実装側に合わせて設計書を直した)
通信例外は relay が `RelayUnavailableError` に包む / `RELAY_RESPONSE_MAX_BYTES` は `request_relay.py` に置く / ステータス区分表は `responseStatus.ts` に分けた。直さなかった既存の古い記述: D v0.1 由来の「admin 実装時」、A v0.1 由来の静的配信担当(HO-59・65)、C 冒頭の「HO-1〜HO-51」。

## 4. 現在の状況・次のアクション

- Web の test-reviewer と web-ui-reviewer は実行中(結合テスト用スタック `loreley-it` を `--keep` で稼働中。web: http://127.0.0.1:8090/admin/opensearch)。終了後にスタックを自分で停止する(`docker compose -p loreley-it -f deploy/compose/compose.yaml -f tests/integration/api/compose.test.yaml down -v --remove-orphans && rm -rf tests/integration/api/data`)。
- レビュー指摘(600px 未満の余白、`previousSnapshot` の改名、`clearErrors` の早期 return、整形ガードのコメントの単位ほか)を実装担当にまとめて依頼し、検証を再実行。UI 仕様の確認結果を E の FARC-U-29・UI 仕様 9 章に反映(「未実施」の更新)。
- document-reviewer でフェーズ 7 の差分を再レビュー → task-reviewer → 全 E2E(725 件)の最終再実行 → ユーザーへ最終報告(整形ガード 8 MiB と 2 MiB 超の制約は、メインエージェントの判断でユーザー未確認である旨を伝える)。
