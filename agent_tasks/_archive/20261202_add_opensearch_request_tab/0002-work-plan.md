# 0002 作業プラン

作成日: 2026-12-03 / 作成: planner(メインエージェントが保存) / 承認: **未(ユーザー承認待ち)** / プラン作成時点の HEAD = `6d39d7a`

## 1. 目的とゴール

Admin View の OpenSearch 画面(O1)を「クラスタ状態」「リクエスト送信」の 2 タブにする。リクエスト送信タブから Admin API の中継 EP を経由して OpenSearch に GET/HEAD のリクエストを送り、結果のステータスと本文を確認できるようにする(GitHub Issue #36)。

完了条件(受け入れ基準):

1. Admin API に EP-15 `POST /opensearch/request` がある。GET/HEAD だけを OpenSearch に中継し、`status`・`content_type`・`body`・`truncated` を返す。OpenSearch が返した 4xx・5xx は 200 応答の `status` に入れる。
2. 次の入力は 400 `invalid_request`(`details.errors`)で拒否する: GET・HEAD 以外のメソッド / 規則に反するパス / HEAD に本文を付けた要求 / 1 MiB を超える要求。
3. 接続不可・タイムアウトは 503 `unavailable`(再試行しない)。応答本文が 1 MiB を超えたら切り詰めて `truncated=true`。
4. 中継の層は `infrastructure/opensearch/request_relay.py` の 1 ファイルのみ。R8 の AST 検査で、送信が 1 か所だけで、送るメソッドが GET/HEAD だけであることを確かめる。偽の OpenSearch(ローカル HTTP サーバー)を使うテストで、GET/HEAD 以外は送信前に失敗することも確かめる。既存の 7 API の許可リストのラッパー・Reader・既存の R8 検査は変えない。
5. O1 を 2 タブ(`?tab=request`)にする。リクエスト送信タブで次ができる: メソッド(GET/HEAD)・パス・本文の入力と実行 / ステータスと本文の表示(JSON は 2 スペース整形、それ以外はそのまま)/ 切り詰め時に「先頭 1 MiB だけを表示しています」/ 400 は入力欄のエラー、503 等は既存のエラー表示 / 入力と最後の結果は同じ画面にいる間だけ保持 / GET/HEAD 以外は画面で選べない。
6. OpenAPI と生成型が最新(`gen:api:check` が通る)。
7. 0001 の 7 章の設計書を新しい版で作成・更新している。
8. 検証がすべて通る: api(pytest・ruff check・ruff format --check)、web(gen:api:check・typecheck・lint・format:check・build・test・test:e2e)、api の結合テスト。

## 2. 確定事項・前提

**ユーザー回答で確定(0001。2026-12-03)**
- メソッドは GET/HEAD のみ。パス任意、本文は GET のみ。確認ダイアログなし。
- O1 を 2 タブにする。結果表示はステータス+整形本文(ハイライト・コピー・所要時間・ヘッダーなし)。
- AAPI-K-1・AF-28・「O1 は読み取り専用」は変えない。改訂するのはアーキテクチャ 2.3 の保証方式と R8 のみ。PD の改訂は別タスク(申し送りのみ)。

**planner が決めた具体値(設計書では「案/実装で決めた内容」として扱い、確定 `-K-` にはしない)**

- **EP**: EP-15 `POST /opensearch/request`(タグ `opensearch`)。ルーター関数 `send_opensearch_request`(生成 SDK 名は `sendOpensearchRequest` 見込み)。既存の `admin/routers/opensearch.py` に足す。
- **リクエスト本文**(`read_body_as`・pydantic strict、既存 2.12 の規約): `method`(必須。`"GET"`/`"HEAD"`、大文字小文字を区別)、`path`(必須・文字列)、`body`(文字列 or null、省略時 null。`""` は本文なし)。
- **検証**(`details.errors[]`): メソッドが GET・HEAD 以外(小文字含む)→ `method`/`unsupported`、必須欠落 → `required`、型違い → `type`、パスが `/` 始まりでない・`//` 始まり・制御文字(U+0000〜U+001F・U+007F)を含む → `path`/`format`、HEAD で非空の本文 → `body`/`exclusive`、未知の項目 → `unknown_field`。`/` 始まりかつ `//` 始まりでないのでスキーム・ホストは通らず、送り先は常に「設定の URL(末尾 `/` 除く)+ path」。全体の上限は既存の本文上限 1 MiB(`common/http/body.py`)。パス単独の長さ上限は設けない。
- **応答(200)**: `status`(integer)、`content_type`(string/null)、`body`(string。UTF-8 `errors="replace"`。HEAD は `""`)、`truncated`(boolean)。応答本文の上限 1 MiB(`RELAY_RESPONSE_MAX_BYTES = 1024 * 1024`)。上限+1 バイトまで読み、超えたら上限で切って `truncated=true`。
- **送信方式**: opensearch-py の `transport.perform_request` は使わず `urllib3.PoolManager` を直接使う(perform_request は 4xx・5xx を例外にし、本文を全部読み、HEAD を真偽値にし、再試行設定に従うため、素通しと 1 MiB 読み止めができない)。`retries=False`・`redirect=False`・`preload_content=False`。タイムアウトは既存 `opensearch_request_timeout_seconds`(10 秒)を接続・読み取りの両方に使う。接続設定は既存 `OpenSearchConnectionConfig`(URL、Basic 認証、`verify_certs`・`ca_certs`)から作る。`Content-Type: application/json` は本文送信時のみ。`Accept-Encoding` は付けない。依存ルール R5 は変更し、`urllib3` の import をファイル単位で `request_relay.py` のみに許す(`LibraryOwners.files`)。
- **中継の層**: `OpenSearchRequestRelay`。公開メソッドは `get(path, body)`・`head(path)`・`close()` のみ。送信は private の `_send_once(method, …)` の 1 か所のみで、先頭で GET/HEAD 以外なら送らず例外(実行時検査)。`_send_once` を呼べるのは `get`・`head` だけで、メソッドは `"GET"`/`"HEAD"` のリテラル。Protocol は `infrastructure/opensearch/ports.py`。
- **実行と失敗**: 既存の `opensearch` 枠(`common/concurrency`)のスレッドで実行。例外(接続・タイムアウト・本文読み取り途中の切断を含む)はすべて 503 `unavailable`。ログは固定の操作名・メソッド・ステータス・例外クラス名のみ(パス・本文・応答は出さない。A 5.5・R11)。Crawler・Indexer に依存しない。
- **前提 P1(許容した副作用)**: `GET /_refresh`、`GET /{index}/_refresh`、`GET _search?scroll=` は送れてしまう(データは変えないが副作用あり)。`GET _flush` は実機確認。2.3 の改訂文に明記する。
- **Web**: タブは `?tab=request`(`tab` なし・未知の値はクラスタ状態)。既存の `q`・`state` はどちらのタブでも URL に残す。`CountTabs` は件数必須なので件数なしの素の `VTabs` を使う(部品の形は UI デザインで決める)。本文の整形は `JSON.parse` で妥当性判定のみ、整形はトークン単位の再インデント(2^53 超の数値の精度を保つため `JSON.stringify` は使わない)。切り詰めた本文は整形しない。送信時、HEAD と空白だけの本文は `body: null`。パス規則はクライアント側でも同じものを検証するがサーバーを正とする。入力と結果はページ単位の composable に置きタブ切替でも保持(保存はしない)。EP-15 は `useMutation`、キャッシュ無効化なし。Web 側タイムアウトは `WRITE_TIMEOUT_MS`(90 秒)。
- **`data-testid`(案。UI 仕様で確定)**: `o1-tabs`・`o1-tab-cluster`・`o1-tab-request`・`o1-request-form`・`o1-request-method`・`o1-request-path`・`o1-request-body`・`o1-request-submit`・`o1-request-result`・`o1-request-status`・`o1-request-output`・`o1-request-truncated`・`o1-request-error`。
- **設計書の版**: 新しい版のファイルを作り、旧版は変えない。各文書冒頭に改訂記録(出典: 本タスクの 0001・本プラン)。ユーザー回答の部分は「ユーザー回答 2026-12-03」、planner が決めた細部は「案/実装で決めた内容」と書く。

## 3. 影響範囲

**Admin API(`apps/api/src/loreley_api/`)**
- 新規: `infrastructure/opensearch/request_relay.py`、`admin/services/opensearch_request.py`
- 変更: `infrastructure/opensearch/ports.py`・`__init__.py`・`connection.py`(必要なら)、`admin/schemas/opensearch.py`、`admin/routers/opensearch.py`、`admin/app.py`・`admin/dependencies.py`、`main.py`(生成と `closers`)、`admin/base/constants.py`
- テスト: `tests/architecture/test_read_only_rules.py`(検査 (f) と自己テスト)、`tests/architecture/dependency_rules.py`・`test_dependency_rules.py`(urllib3 をファイル単位で許可)、`tests/infrastructure/opensearch/test_request_relay.py`(`tests/fakes/local_http_server.py` 使用)、`tests/admin/` の EP-15、`tests/fakes/` の偽の中継と Protocol 適合、必要なら秘密情報非出力テスト

**Web(`apps/web/`)**
- 生成物: `openapi/admin-v1.json`、`src/admin/api/generated/*`(`npm run gen:api`。手編集しない)
- `src/admin/api/responseShapes.ts`(+contract テスト。`errorTable` は EP-15 のエラー扱いを確認)
- 新規 `src/admin/queries/mutations/opensearch.ts`(`useOpenSearchRequestMutation`)
- `src/admin/features/opensearch/`: `opensearchParams.ts`(`tab`)、`pages/OpenSearchPage.vue`(タブ化。「最終更新・更新」はクラスタ状態タブのみ)、新規 `composables/useOpenSearchRequest.ts`・`models/requestForm.ts`・`models/responseBody.ts`・`components/OpenSearchRequestPanel.vue`(名前は既存慣例に合わせる)
- テスト: 上記各 `*.test.ts`、`pages/OpenSearchPage.test.ts`、`tests/support/fixtures/opensearch.ts`、`tests/e2e/opensearch.spec.ts`

**結合テスト**: `tests/integration/api/test_70_opensearch_request.py`(新規)

**設計書(版は最新版 +1)**
- UI: `docs/v0.x/ui-design/admin/opensearch-v0.2.md`、`mockups/admin-opensearch-v0.2.html`、必要に応じ `admin-view-v0.2.md`(route の `tab`)・`design-system-v0.2.md`(新部品を DS に足す場合のみ)
- 機能: `system-design/ui-admin/ui-admin-functions-v0.3.md`(AF-17 の範囲に「読み取りのリクエスト送信(GET/HEAD)」追記、AF-28 は将来拡張のまま。6.1・AF-U-2 の PD 追従に中継 EP を追記)
- Admin API: `api/admin/admin-api-v0.3.md`(1.1〜1.4、2.3 の EP 列、7.2 に EP-15、10 章、11.3 に新 AAPI-P)、`admin-api-architecture-v0.3.md`(2.3 改訂、2.4 に EP-15、5・7・8 章、11 章の 8、12.3 に新 AAA-P)、`admin-api-module-structure-v0.2.md`(4.8、5 章、6 章 R5・R8、7 章)
- API 共通: `api/api-base-design-v0.2.md`(HO-7 に中継 EP、HO-39 に urllib3 のファイル単位許可、BAPI-U-7 にも触れる。追従改訂の申し送りはこの章に集約)
- フロントエンド: `ui-admin/frontend/ui-admin-frontend-architecture-v0.4.md`(5.6 URL 対応表の `tab`、mutation 一覧)、`ui-admin-frontend-module-structure-v0.4.md`(O1 の feature 構成、`queries/mutations`、EP 対応表に EP-15)
- 対象外: PD・SD(申し送りのみ)、Crawler・Indexer の文書

## 4. 実装フェーズ

**フェーズ 0: 準備**(メインエージェント)
- 実装開始時点の HEAD の SHA を作業記録に残す(レビューの比較基準)。

**フェーズ 1: UI デザイン**(`web-ui-designer`。フェーズ 2 と並行可)
- `opensearch-v0.2.md` とモック v0.2: 2 タブ構成と #22 の改訂 / 「最終更新・更新」をクラスタ状態タブのみ表示 / タブの URL(`push`/`replace` の別)/ リクエスト送信タブの部品・ラベル・プレースホルダー・ヘルプ / HEAD 時の本文無効化の見せ方 / 実行中表示 / 結果ステータスの見せ方と等幅スクロール領域 / 切り詰め文言 / 400・503 のエラー表示 / 未実行の空状態 / a11y(タブとパネルの関係、結果のライブリージョン)/ `data-testid` / 画面説明文「この画面は読み取り専用で…」の見直し
- 2 章の確定値を出発点とし新機能は足さない。必要なら `admin-view`・DS も改版。
- **配置・文言・タブの URL の扱いは、メインエージェントがユーザー承認を取ってからフェーズ 5 に進む。**

**フェーズ 2: システム設計書の改版**(`document-writer`。UI 以外はフェーズ 1 と並行可。フロントエンドの 2 文書はフェーズ 1 承認後)
- 3 章の Admin API・機能設計・API 共通・フロントエンド文書を 2 章の確定値で作成。
- アーキテクチャ 2.3 改訂の要点: 既存 (1)〜(5) は既存 Reader・ラッパーの規定として残す / (6) を新設(中継の層は GET/HEAD のみ・パス任意・送信 1 か所・urllib3 直接・再試行とリダイレクト追従なし・応答 1 MiB まで・P1 の副作用許容)/ 機械検査の限界を記載。
- 未確認(NDJSON の挙動、`GET _flush`)は「実装時に確認」と明記。

**フェーズ 3: 設計レビュー**(`document-reviewer`。フェーズ 1・2 の後、実装の前)
- 対象: フェーズ 1・2 の新版の全ファイル。観点: 0001 との一致、旧版との差分、文書間整合(EP-15 の項目名・R8・AF 対応)、版の参照、決定区分の書き方。指摘対応は 7 章。

**フェーズ 4: Admin API と OpenAPI**(`code-implementer`。フェーズ 3 に依存)
1. `request_relay.py`、Protocol、組み立て(`main.py` で生成し `closers` に登録)
2. スキーマ・サービス・ルーター(EP-15)
3. R8 検査 (f) 追加(既存 (a)〜(e) は変えない): `infrastructure/opensearch` で送信呼び出し(`SEND_METHOD_NAMES`)があるのは `request_relay.py` の `_send_once` 1 か所のみ / その method 引数は `_send_once` の引数 `method` / `_send_once` の呼び出しは第 1 引数がリテラル `"GET"`/`"HEAD"` / 公開メソッドは `{get, head, close}` で `method`・`url`・`headers` を受ける公開引数なし / 送信の指定が `retries=False`・`redirect=False`・`preload_content=False` / `**kwargs` を素通ししない / 検出器の自己テスト(負例)。R5: `urllib3` を `request_relay.py` にのみ許し、他の `infrastructure/opensearch/*.py` では拒否されることを確認
4. 単体テスト: 中継の層(ローカル HTTP サーバー: GET・HEAD がそのメソッドで届く / 本文と `Content-Type`、本文なしは `Content-Type` なし / 4xx・5xx 素通し / `_cat` テキスト / 1 MiB ちょうどは `truncated=false`・1 MiB+1 は `true`(マルチバイト途中切断含む)/ リダイレクト非追従 / 再試行しない(受信回数)/ 接続拒否・タイムアウトで例外 / `_send_once("POST"/"DELETE"/"get")` は送信せず失敗 / Basic 認証ヘッダー / パスワードが `repr`・ログに出ない)、サービス・ルーター(2 章の検証表の全行。正例 `/`・`/_cat/indices?v`・`/_search?q=a:b`・`/_msearch` / `""` は本文なし / 4xx を `status` に入れて 200 / 例外 → 503 / 1 MiB 超の要求 → 400 / ログにパス・本文が出ない)
5. `apps/web` で `npm run gen:api` を実行し生成物を更新
- 検証: `apps/api`: `uv run pytest`・`uv run ruff check`・`uv run ruff format --check`、`apps/web`: `npm run gen:api:check`・`npm run typecheck`

**フェーズ 5: Web(Admin View)**(`code-implementer`。フェーズ 1 の承認とフェーズ 4 の生成型に依存)
1. `responseShapes` に EP-15、mutation、`opensearchParams`(`tab`)、タブ化ページ、リクエスト送信パネル・composable・純関数を UI 仕様 v0.2 に従って実装
2. EP-15 のエラー文言確認: POST なので `describeError` 等が書き込みの「結果不明」系の文言を出していないか見て、出ていれば UI 仕様の文言に合わせる
3. テスト: 整形(ネスト、空オブジェクト・配列、文字列内エスケープや `{` `,`、2^53 超の数値不変、非 JSON はそのまま、切り詰め本文は整形しない)/ パス検証 / 送信値(HEAD・空白だけは null)/ タブと URL(既定、`?tab=request`、未知値、`q`・`state` 残存)/ 「最終更新・更新」がクラスタ状態タブのみ / タブ切替で入力・結果保持 / 実行中ボタン無効 / 400 の項目エラー・503 のエラー表示 / OpenSearch の 404 等が通常結果として出る / 切り詰め文言 / メソッド選択肢が GET/HEAD のみ / E2E(mockApi で 200 JSON・`_cat` テキスト・OpenSearch 404・400・503)
- 検証(`apps/web`): `npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check && npm run build && npm run test && npm run test:e2e`(E2E はポート 15173 で約 18 分)

**フェーズ 6: 結合テストと実機確認**(`code-implementer`。フェーズ 4 に依存、フェーズ 5 と並行可)
1. `test_70_opensearch_request.py`: `GET /`・`GET /_cluster/health` が 200 JSON / `HEAD /{存在するインデックス}` が 200 で本文空、存在しないものは 404 / `GET /_cat/indices?v` がテキスト / 存在しないパスで OpenSearch の 404 が `status` に入る / 本文つき `GET /{index}/_search` / `POST`・`DELETE` が 400 で OpenSearch に届かない(インデックスが残ることで確認)
2. 実機確認と記録: NDJSON を `application/json` で送ったときの `_msearch` の挙動、`GET /_flush` の可否。結果は作業記録に残しフェーズ 7 で設計書へ反映。NDJSON が拒否される場合は方式を変えず「NDJSON は送れない」と設計書・UI 仕様のヘルプに書き、メインエージェントがユーザーに報告する。
3. 実行は `scripts/run-api-integration-test.sh`(ポート 9200・8000・8001)。別プロジェクトの Fess が 9200 を使っていることがあるので、他のコンテナは勝手に止めない。止められないときはユーザーに確認。
- 依頼文に必ず書く: `rm`・`cp` は `/bin/rm -f`・`/bin/cp -f`、完了後に起動したプロセス・コンテナが止まったことを `ps` 等で確認。

**フェーズ 7: 設計書への実装結果の反映**(`document-writer`。フェーズ 4〜6 に依存)
- フェーズ 2 の新版(本タスクで新規作成のため版は上げず追記)に、実装で確定した名前(operationId、ファイル名、検査 (f) の内容)、実機確認結果(NDJSON、`_flush`)、実装とのずれを反映。参照先の版を grep し実装と突き合わせる。

## 5. テスト方針

- 単体: api(中継の層、検証、写像、ログ)、web(純関数、composable、ページ)。境界値: 応答 1 MiB と 1 MiB+1、要求 1 MiB 超、マルチバイトの切れ目、2^53 超の数値
- 安全性: R8 (f) の AST 検査と検出器の自己テスト、R5 の依存検査、実行時検査(GET/HEAD 以外は送信前に失敗)、結合テストで POST/DELETE が OpenSearch に届かないこと
- 契約: `gen:api:check`、responseShapes の contract テスト
- E2E: 2 タブ、送信と表示、エラー表示
- 結合: 実際の OpenSearch での GET/HEAD、4xx 素通し、テキスト応答、本文つき検索
- リグレッション: 既存テストがすべて通る。EP-12 と O1 のクラスタ状態タブの表示が変わらない(既存 `OpenSearchPage.test.ts`・`opensearch.spec.ts`)

## 6. レビューフェーズ

- 比較基準: フェーズ 0 の SHA との差分。渡す文脈: 0000、0001、本プラン、各フェーズの作業記録。対象ファイルは依頼ごとにパス一覧で明示。

1. **`code-reviewer` と `test-reviewer`**(並列。読み取り専用の保証に関わるため `code-reviewer` は省略不可)
   - 対象: `apps/api/`(src・tests)、`apps/web/`(src・tests。生成物は差分確認のみ)、`tests/integration/api/`
   - 観点: 書き込み系メソッドを送る経路がないこと(検証・層・実行時・AST の多重化)/ パス検証の抜け(ホスト差し替え不可)/ 応答上限とメモリ / 秘密情報・パス・本文がログに出ないこと / 例外 → 503 / XSS(`v-html` 不使用)/ 整形の正しさ / 境界値・負例のテスト充足
2. **`web-ui-reviewer`**
   - 対象: O1 の 2 タブ(クラスタ状態タブのリグレッション含む)。メインエージェントが先に独立したテスト環境(compose と結合テスト用 OpenSearch 等)を起動し確認用インデックスを用意して URL を渡す。
   - 変更操作の範囲: リクエスト送信タブからの GET/HEAD の読み取り(`/`、`/_cat/*`、`/_cluster/health`、`/{index}/_search` など)のみ。`_refresh`・`_flush`・`scroll` は送らない。
   - 照合先: `opensearch-v0.2.md`、モック v0.2
3. **`document-reviewer`**: フェーズ 3 で設計段階のレビュー、フェーズ 7 の後に反映差分を再レビュー

## 7. レビュー指摘への対応

- Critical / Important: 該当フェーズの担当が修正し、そのフェーズの検証を再実行してから同じレビュアーに再レビューを依頼。解消するまでレビューフェーズを完了としない。
- Suggestion / Nitpick: メインエージェントが対応要否を判断し理由を作業記録に残す。要件にない機能の追加(履歴、コピー、ハイライト、GET/HEAD 以外のメソッド等)になる指摘には対応しない。

## 8. タスクレビューフェーズ

含める。理由: 実装フェーズが複数あり複数セッションにまたがる見込みであること、読み取り専用の保証というセキュリティ上の性質を改訂すること。
- 6 章のレビュー完了・作業記録と STATUS.md が最新になってから、`task-reviewer` に `agent_tasks/20261202_add_opensearch_request_tab/` 配下すべてを渡す。Critical / Important は該当工程に差し戻し、修正後に再レビュー。Suggestion / Nitpick は対応判断を作業記録に残す。

## 9. リスクと対策

| リスク | 対策 |
| --- | --- |
| 認証のない画面から全インデックス(`loreley-*` 含む)を読める | 前提(PD §6.1。localhost の信頼環境)として設計書に明記。既存の O1・検索と同じ範囲 |
| P1 の副作用(`_refresh`、スクロールコンテキスト、`_flush` の可能性) | ユーザー回答で許容済み。2.3 に明記。スクロールコンテキストは保持期限で消える |
| ホスト差し替え(SSRF) | `/` 始まりかつ `//` 始まりでないパスのみ設定 URL に連結。リダイレクト非追従。テストで確認 |
| 巨大な応答によるメモリ・時間の消費 | 1 MiB+1 で読み止め。タイムアウト 10 秒。`opensearch` 枠で実行 |
| `opensearch` 枠(16)の占有で他の読み取りが遅れる | 手動で 1 件ずつ、10 秒で必ず終わる。問題になれば枠を分ける(今回はしない) |
| NDJSON が `application/json` で拒否される | フェーズ 6 で実機確認。拒否時は文書化してユーザーに報告(方式は変えない) |
| 整形で数値の精度が落ちる | トークン単位の再インデント。テストで確認 |
| POST の EP なので Web が書き込み扱いの文言を出す | フェーズ 5 の 2 で確認しテスト |
| R8 の機械検査の限界(動的呼び出し、別名) | 実行時検査と偽サーバーのテストで多重化。限界は設計書に記載 |
| セキュリティ有効の OpenSearch での権限 | BAPI-U-7(読み取りの最小権限)の範囲。api 用ユーザーの権限でさらに絞られる |

ロールバック: コミット単位で戻せる。インデックスのマッピング・設定は変えないのでデータ移行は不要。

## 10. 未解決事項

- UI の配置・文言・タブの URL の扱い(`push`/`replace`、クラスタ状態の取得タイミング)はフェーズ 1 でユーザー承認が必要。
- NDJSON を `application/json` で送ったときの OpenSearch 3.9 の挙動と `GET _flush` の可否はフェーズ 6 で実機確認。
- PD の追従改訂は別タスク(ui-admin-functions v0.3 の 6.1・AF-U-2、api-base-design v0.2 の HO-7 に記載)。
