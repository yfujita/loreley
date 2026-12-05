# 0002 作業プラン(20261202_validate_delete_rerun_in_admin_api)

日付: 2026-12-04
入力: 0000-requirements-definition.md、0001-requirements-clarification.md(Q1〜Q3 は確定済み)
作成: planner(承認状態は末尾「承認状況」を参照)

## 1. 目的とゴール

古い削除ジョブから「削除を再実行」したときに、同じ `source_id` で再登録されたデータソースが削除されてしまう問題(GitHub Issue #38)を、Admin API 側の検証で防ぐ。

**完了条件**
- [ ] 仕様が設計書に反映されている(A v0.3 に HO-70、B v0.4 に EP-05 の新仕様)
- [ ] `POST /sources/{id}/delete-jobs?rerun_of={job_id}` について:
  - 再登録後の同じ `source_id`(`active`)に古いジョブ ID を指定すると 409 `delete_rerun_not_allowed` で拒否され、Crawler には送られない
  - `deleting` で、最新の削除ジョブが指定 ID と一致し `failed` のときは従来どおり 202
- [ ] `rerun_of` なしの EP-05(DLG-2 の初回削除)は動作が変わらない
- [ ] S1・S2・J2 の「削除を再実行」が `rerun_of` を送る。409 のときは「状態が変わった。再読み込みを」の趣旨の表示と再読み込みの導線を出す。J2 の precheck は残す
- [ ] API・Web・(承認されれば)結合テスト、ビルド、リントがすべて通る

## 2. 確定事項・前提

### 2.1 確定事項(0001 のユーザー回答)
- Q1: EP-05 に任意クエリ `rerun_of`(削除ジョブ ID)。指定時のみ「`deleting`・最新の削除ジョブ ID が一致・`failed`」を検証、不成立は 409。指定なしは従来どおり。本文を読まない規約維持、再実行専用 EP は作らない(G3-1)
- Q2: 新エラーコード 1 つ、`details` なし。UI は precheck 失敗と同趣旨の文面で再読み込みへ誘導。対象なしは従来どおり 404 `source_config_not_found`
- Q3: EP-10 は広げない。`decide_rerun` は `source_delete` を `not_crawl` のまま。J2 は EP-02 による出し分けと precheck を維持

### 2.2 前提(推奨案。3 章 U1〜U6 で承認を取る)
- P1 パラメータ名: `rerun_of`
- P2 形式不正: `rerun_of` が空、または job_id 規則(空でない・UTF-8 256 バイト以内・制御文字/孤立サロゲートなし。`read_job_id` と同じ `_is_valid_job_id`)違反は 400 `invalid_request`(`details.errors=[{field:"rerun_of", reason:"format"}]`)。`rerun_of` 以外の未知クエリは従来どおり 400 `unknown_field`。重複指定は FastAPI 標準(最後の値)
- P3 エラーコード: `delete_rerun_not_allowed`(409、`retryable=false`、`details` なし)
- P4 検証順序(`rerun_of` 指定時、Crawler 中継の前):
  1. R-2 でデータソース設定を読む。失敗は 503 `unavailable`、なしは 404 `source_config_not_found`。どちらも中継しない
  2. `status` が `deleting` でなければ 409
  3. R-3(`latest_by_source`)で最新の `source_delete` を読む。失敗は 503 `unavailable`
  4. 最新の削除ジョブなし・ID 不一致・保存上の `status` が `failed` でない場合は 409。読めない値も 409
  5. 通れば従来どおり中継(`lock_held`・`maintenance_enabled` 等は Crawler の応答を写す)
- P5 再実行できるのは削除ジョブが `failed` のときだけ(リース切れ=保存上 `running` は対象外。現行 S2 と同じ)
- P6 競合: 検証から中継までの隙間は受け入れ、Crawler は変えない。R-3 は検索で反映が最大約 1 秒遅れ、新しい削除ジョブ起動直後は古い ID が検証を通ることがあるが、その場合は Crawler が 409 `lock_held` で拒否する。再登録は R-2(実時間 GET)の `status=active` で確実に 409
- P7 S1・S2 に precheck は新設しない。J2 の precheck は二重の防御として残す
- P8 残存リスク: `rerun_of` なしで API を直接呼ぶと従来どおり初回削除として扱われ検証されない。Issue #12(認証)の範囲として受け入れ、B 2.10 に明記
- P9 HO-66 は書き換えず、HO-70 から相互参照
- P10 「サーバーは確かめない」コメント(`apps/web/src/admin/lib/deleteRerun.ts:2`、`SourceDeleteRerunDialog.vue:2-6`)と `apps/api/README.md:43` の EP-05 説明を新仕様に合わせる

## 3. ユーザー承認が必要な項目

| # | 項目 | 推奨案 | 代替案 |
| --- | --- | --- | --- |
| U1 | パラメータ名と形式不正の扱い | P1・P2(`rerun_of`。形式不正は 400 `invalid_request`) | 形式不正も 409 に寄せる |
| U2 | エラーコード名 | `delete_rerun_not_allowed` | `delete_rerun_conflict` など |
| U3 | 設計書の改版範囲 | A `api-base-design-v0.3.md`(HO-70)と B `admin/admin-api-v0.4.md` のみ新版。C・D・E・F・画面仕様・機能設計への追従は HO-70 に「未対応」と記録し Issue #39 へ | C v0.4・D v0.3 も本タスクで改版 |
| U4 | 409 の UI 文面 | 見出し「削除を受け付けられませんでした: 状態が変わっています」、本文「データソースの状態が変わったため、この削除ジョブは再実行できません。再読み込みして、最新の状態を確認してください。」「削除は実行されていません。」、操作は「再読み込み」(再試行なし、`canRetry=false`) | precheck の `stateChangedFailure` 文面を流用(実際は送信済みで不正確) |
| U5 | 結合テストを足すか | 足す(小規模)。(a) `test_60_source_deletion.py` に「削除完了→同じ ID で再登録→古い削除ジョブ ID を `rerun_of` に指定→409 でデータソースが残る」(新 AIT 番号)。(b) AIT-91(`test_90_component_failures.py:433`)の復旧後再実行を `rerun_of` 付きにし、直前に誤った ID で 409 も確認。support の `start_source_delete` に任意の `rerun_of` を追加 | 足さず API 単体テストと Web E2E(モック)のみ |
| U6 | 0001 の前提(P4〜P10) | 上記のとおり承認 | 個別修正 |

## 4. 影響範囲

**設計書(新版。旧版は変更しない)**
- `docs/v0.x/system-design/api/api-base-design-v0.3.md`(新規。v0.2 基準): 冒頭(版・改訂履歴・HO 範囲を HO-1〜HO-70)、0章の ID 体系、9.1、9.2.13 新設(HO-70)
- `docs/v0.x/system-design/api/admin/admin-api-v0.4.md`(新規。v0.3 基準): 改訂履歴、1.1・1.2(AF-16)、2.3(code 表)、2.10(P8)、2.12(EP-05 クエリ)、3.5 EP-05(リクエスト・検証・エラー表に 409 と 503 `unavailable`)、4.1、9.2.6、10.2、11.3(新しい案 ID、想定 AAPI-P-48)
- A・B の相互参照する版の表記(B → A v0.3、A → B v0.4)。`CLAUDE.md` は変更不要

**API(`apps/api`)**
- `src/loreley_api/admin/base/codes.py:6-24`: `ErrorCode.DELETE_RERUN_NOT_ALLOWED`
- `base/errors.py:14-32`: 固定メッセージと生成関数
- `schemas/errors.py:74-89`: `STATUS_OF_CODE` に 409
- `routers/request_input.py`: `rerun_of` を読む依存関係
- `routers/sources.py:97-112`: EP-05 許可クエリを `{"rerun_of"}`、`responses` に `DELETE_RERUN_NOT_ALLOWED`・`UNAVAILABLE`、サービスへ `rerun_of` を渡す
- `derivation/`: 可否判定の純関数を新設(例 `delete_rerun.py`)。`derivation/rerun.py` は変えない(Q3)
- `services/source_commands.py:65-75`: `start_delete(source_id, rerun_of=None)`。`sources`・`jobs` の Reader と `runner` を受け取り P4 の順で検証してから中継
- `dependencies.py:102`: `SourceCommandService` に Reader と `runner` を渡す
- テスト: `tests/admin/routers/test_source_commands.py`、`test_sources.py`、`tests/admin/services/test_source_commands.py`、新 derivation テスト、`tests/admin/base/test_errors.py`、`tests/admin/test_openapi.py`、`tests/architecture`
- `apps/api/README.md:43`

**Web(`apps/web`)**
- `openapi/admin-v1.json`・`src/admin/api/generated/*`: `npm run gen:api` で再生成(手編集しない)
- `src/admin/api/errors/errorTable.ts`: `ADMIN_ERROR_CODES` に追加(15 種)、`delete_rerun_not_allowed: { scope:'admin', httpStatus:409, read:'unexpected', write: EXPECTED_ALERT }`。コメントの「14 種」を直す
- `errorTable.test.ts`、`errorTable.contract.test.ts:52-57`(16→17、`delete_rerun_not_allowed → start_source_delete`)、`describeError.test.ts`(必要に応じて)
- `dialogs/source-delete/SourceDeleteRerunDialog.vue`: `open` が `sourceId` と `jobId` を受け取り、`execute` で `query: { rerun_of: jobId }` を送る。J2 の `verify` は `fetchLatestSource` のみ。冒頭コメントを直す
- `dialogs/source-delete/refusal.ts`: 再実行の失敗で `delete_rerun_not_allowed` を U4 表示(reload、`canRetry=false`)。DLG-2 の `sourceDeleteFailure` は変えない
- `features/sources/models/sourceRow.ts`: `deleteJobId: string | null` を追加
- `SourcesListPage.vue:73-75`、`SourceDetailPage.vue:123-125`(`detail.delete_job.job_id`)、`features/jobs/pages/JobDetailPage.vue:99-100`(`current.job_id`): 削除ジョブ ID を渡す。ID がなければダイアログを開かないガード
- `lib/deleteRerun.ts:2-3`: コメント修正(判定は変えない)
- テスト: `SourceDeleteDialog.test.ts`、`refusal` テスト、`sourceRow` テスト、E2E `tests/e2e/sources.spec.ts`・`jobs.spec.ts`(`mockApi` の `searchParams` で `rerun_of` 確認、409 表示ケースを 1 本以上)

**結合テスト(U5 承認時)**
- `tests/integration/api/support.py:461`、`test_60_source_deletion.py`、`test_90_component_failures.py:433` 付近、`tests/integration/api/README.md`

## 5. 実装フェーズ

開始前に基準コミット SHA(`git rev-parse HEAD`)を作業記録に残す。各フェーズ終了時に作業記録と `STATUS.md` を更新する。

- **フェーズ1 設計書の新版(document-writer)**: A v0.3(HO-70)、B v0.4。HO-70 には Issue #38 対策の概要、出典(0001・0002)、追従が要る文書(U3 推奨なら C・D・E・F・画面仕様・機能設計)、HO-66 との関係、状態(A・B 反映済み/他は未対応で Issue #39)を書く。改訂履歴は「ユーザー回答」と「案/実装で決めた内容」を分ける。検証: リンク・版表記・HO/AAPI ID 重複なし(grep)。7.1 のレビュー後にフェーズ2へ
- **フェーズ2 Admin API 実装と単体テスト(code-implementer)**: 4 章の API 変更。テストケース: `rerun_of` なし→従来どおり中継(Reader を読まない)/成立→202/`active`・ID 不一致・`running`/`queued`/`succeeded`・削除ジョブなし・読めない値→409 で Crawler 呼ばず/設定なし→404/R-2・R-3 失敗→503/形式不正(空・257 バイト・制御文字)→400/未知クエリ→400 `unknown_field`/Crawler の `lock_held`・`maintenance_enabled` の写像不変。検証: `cd apps/api && uv run pytest && uv run ruff check && uv run ruff format --check`
- **フェーズ3 OpenAPI 再生成と Web UI 追従(code-implementer)**: `npm run gen:api` 後に 4 章の Web 変更とテスト。検証: `npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check && npm test && npm run build && npm run test:e2e`。依存: フェーズ2
- **フェーズ4 結合テスト(U5 承認時。実装 code-implementer、実行メインエージェント)**: `scripts/run-api-integration-test.sh -k "test_60 or test_90"`、最後に全体。ポート 9200/8000/8001 が別プロジェクトに使われていたら他のコンテナは止めずユーザーへ報告。test-reviewer の変異確認と同時に実行しない。フェーズ3と並行可
- **フェーズ5 設計書への実装結果反映(必要時のみ)**: 設計と食い違った点・決まった名前を B v0.4・HO-70 に追記。差がなければ省略し作業記録に書く

## 6. テスト方針
- API 単体: 判定純関数は表形式で網羅。サービスは InMemoryReaders と Crawler fake で「中継したか」を必ず確認(409・404・503 で中継しないことが本体)。ルーターはクエリ検証と OpenAPI 宣言
- Web 単体: 3 入口(S1・S2・J2)で `rerun_of` を送る、409 で U4 表示と reload、J2 precheck が先に働く、DLG-2 は `rerun_of` を送らない
- 契約: errorTable と OpenAPI の対応(17 種)、`gen:api:check` 差分なし
- E2E(モック): S1・S2・J2 の送信クエリ、409 表示。「競合」は precheck 後に状態が変わり EP-05 検証で 409 になるケース(単体と E2E)
- 結合(U5): 再登録後に古い ID が 409 でデータソースが残る、正しい ID の再実行が 202 で完了

## 7. レビューフェーズ
比較基準: 実装開始時の基準 SHA。各レビューに 0000・0001・0002 と該当作業記録を渡す。
- 7.1 設計書(フェーズ1後、document-reviewer): A v0.3・B v0.4(v0.2・v0.3 との差分)。Q1〜Q3・U1〜U6 との一致、HO/AAPI ID 整合、旧版未変更
- 7.2 実装(フェーズ3・4後、code-reviewer と test-reviewer 並列): 4 章の変更ファイル(生成物は生成結果であることのみ確認)。code-reviewer は省略しない(データ削除に直結)。変異確認中は結合テスト・E2E を実行しない
- 7.3 Web UI(web-ui-reviewer): メインエージェントが事前に compose スタック(`127.0.0.1:8090/admin/`)とデータを用意(テスト用データソース登録、Indexer 停止で削除失敗→`deleting`+`failed`)。フロー: (1) S2 で再実行ダイアログを開いたまま別経路(curl で正しい `rerun_of` 付き EP-05)で状態を変え実行→409 表示と「再読み込み」で最新化、(2) S1・J2 の通常成功。変更操作可、対象はこのタスク用データソースのみ
- 7.4 指摘対応: Critical・Important は修正し同じレビュアーで再レビュー。Suggestion・Nitpick は判断して作業記録に残す

## 8. タスクレビュー(task-reviewer)
実施する(複数フェーズ・データ削除に関わる高リスク変更のため)。7 章完了後。観点: 要件・確定事項・プラン・作業記録・差分の一致。Critical・Important は該当フェーズに差し戻す。

## 9. リスクと対策
| リスク | 対策 |
| --- | --- |
| R-3 反映遅れ(約 1 秒) | Crawler ロック(409 `lock_held`)で防止(P6)。再登録は R-2 実時間 GET で確実に 409 |
| `rerun_of` なしの直接呼び出し | B 2.10 に残存リスク明記、Issue #12 に委ねる(P8) |
| EP-05 に 503 `unavailable` 追加で UI 扱いが変わる | 単体テストで表示確認 |
| E2E 不安定(`20261202_stabilize_admin_e2e` は未実施で完了扱い) | 関係テストのみ再実行して切り分け、既存か今回かを記録 |
| 結合テストのポート衝突 | 他コンテナは止めずユーザーへ報告 |
| ロールバック | 追加クエリとコードのみで保存データは不変。基準 SHA まで revert、設計書は新版ファイル削除 |

## 10. 未解決事項
- U1〜U6 の承認
- C・D・E・F・画面仕様・機能設計への追従は、U3 推奨案では HO-70 に記録し Issue #39 へ

## 承認状況
承認済み(2026-12-04。U1〜U6 すべて推奨案どおりユーザーが承認)。実装開始時の基準コミット SHA: 403eaf3d4a53ef0845bf8ad68869c2ded7e5e224
