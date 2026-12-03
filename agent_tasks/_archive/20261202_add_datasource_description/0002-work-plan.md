# 0002 作業プラン

作成日: 2026-12-02 / 作成: planner(メインエージェントが保存) / 承認: 済(2026-12-02 ユーザー承認)。フェーズ 0: 実装開始時点の HEAD = `1c1dccc`(レビューの比較基準。作業ツリーは agent_tasks 配下の変更のみ)

## 1. 目的とゴール

データソース設定に説明(`description`)を任意項目として追加する。登録・更新・取得で保持し、Admin View の S2・S3・S4 で入力・表示できるようにする。MCP は実装しないが、MCP と Search API にそのまま渡せるデータを保持し、設計書に返却項目として書き足す。

完了条件(受け入れ基準):

1. Crawler の `POST /sources`・`PUT /sources/{id}` が `description`(文字列または null。省略すると null)を受け付けて保存し、応答本文に含める。同じ内容かの判定(冪等の 200・409、更新の Unchanged)でも説明を比べる。
2. Admin API の EP-03・04 が `description` を受け付ける。前後の空白を除き、空なら null にする。除いたあとで 1,000 文字(コードポイント数)を超えたら 400 `invalid_request`(`field=description`, `reason=range`)。EP-02・03・04 の応答に `description` が入る。EP-01 は変えない。
3. 説明を持たない既存レコードは、Crawler でも Admin API でも null として正常に読める(malformed にしない)。
4. `loreley-sources` のマッピングに `description` を追加する(索引しない)。既存環境にも `init-indices.sh` の再実行で反映される。
5. OpenAPI(`admin-v1.json`)と生成型(`types.gen.ts`)が最新(`gen:api:check` が通る)。
6. Admin View で、S3・S4 で説明を入力でき(複数行・1,000 文字まで・クライアント側でも上限検証)、S2 の設定値カードで改行を保って表示できる(HTML として解釈しない。未設定は「未設定」)。
7. 設計書を新しい版で更新する(PD・SD・Crawler・Admin API・UI)。SD §5.3 `list_sources` の「名前」は `source_id` に直す。
8. 単体テスト・リント・型検査・ビルド・E2E・結合テストがすべて通る。

## 2. 確定事項・前提

確定事項(0001 のユーザー回答): 任意・1,000 文字・改行可・前後空白除去・空は null。MCP Server/Search View は実装せず、SD の `list_sources` と `GET /api/sources` に `description` を追記し §5.3 の「名前」を `source_id` に直す。Admin View は S2(設定値カード)・S3・S4 のみ(S1・EP-01 は変えない)。自動生成はスコープ外。

planner が既存の慣例に合わせて決めた事項:

- **入力検証の分担**(ratio_threshold の範囲は Admin API だけ(CA-K-16・CAPI-K-3)、Crawler の規則は複製しない(AAPI-K-5)に倣う)
  - Admin API(`services/source_commands.py` の `_validate_settings`): 正規化(`str.strip()`、空なら null)と上限(正規化後のコードポイント数 ≤ 1,000、超過は `range`)。定数は `admin/base/constants.py` に `DESCRIPTION_MAX_CHARS = 1000`。型違いは pydantic strict で `type`。
  - Crawler(`sources/validation.py` の `check_description`): 文字列または null(違反は `type`)と、孤立サロゲートを含まないこと(`format`)だけを見る。長さ・空白は見ず、値はそのまま保存する。
  - Web: 上限だけクライアント側でも検証(サーバーを正とする)。文字数は `[...text].length`。
- **項目の受け渡し**: Crawler・Admin API とも `description` は省略可で、省略すると null。更新は全置換なので省略で null 上書き。Admin API から Crawler へは常に明示送信(null も送る)。`crawler_mapping/table.py` の `_SETTING_FIELD_NAMES` に `"description": "description"` を追加。
- **保存値の読み方**: キー無し/null → null、文字列 → その値、それ以外 → 形式不正(Crawler は `MalformedSourceRecord.invalid_fields`、Admin API は `unavailable.description=malformed`)。
- **マッピング**: `"description": { "type": "text", "index": false }`。`sources.json` は `dynamic: strict` のため、`init-indices.sh` で `loreley-sources` にも `extend_mapping` を呼ぶ。`extend_mapping` のコメントは strict も含む書き方に直す。
- **Indexer への開始通知・`settings_snapshot`** には含めない(`crawl/snapshot.py` は 6 項目固定。リグレッションテストで確認)。
- **制御文字**: 改行以外は検証しない(MVP。表示は Vue の補間でエスケープ)。
- **Web の表示と入力**(最終は UI デザイン仕様に従う。初期案):
  - S3・S4: 「基本」カードの「種別」の下に `v-textarea` と文字数カウンタ。
  - S2: 設定値カードの「種別」の次に「説明」の行。`white-space: pre-wrap` + `overflow-wrap: anywhere`。null は「未設定」(補助色)、読めないときは既存の「—」。
  - S4 で説明が読めないときは入力欄を空にし、既存の「読めない項目」警告に「説明」を加える。ただし既存警告文「値を入力するまで変わりません」は説明には当てはまらない(空のまま保存すると未設定)ので、文言はデザインフェーズで直す。
- **設計書の版**: 慣例どおり新しい版のファイルを作る(旧版は変えない)。各文書冒頭に改訂の記録(出典: タスク名・0001・本プラン)。決定の区分は、ユーザー回答の部分を「ユーザー回答 2026-12-02」、planner 決定の細部を「案/実装で決めた内容」とし、確定(`-K-`)には付け替えない。

## 3. 影響範囲

Store・infra:
- `infra/opensearch/schema/sources.json`(項目追加)
- `infra/opensearch/init-indices.sh`(コメント、`:167` の後に `extend_mapping "$SOURCES_INDEX_NAME" sources.json`)

Crawler(`apps/crawler/src/loreley_crawler/`):
- `sources/records.py`(`SourceSettingsInput`・`SourceRecord`・`build_body`・`parse_stored_source`)
- `sources/validation.py`(`check_description` 追加、`validate_source_values` に組み込み)
- `sources/source_store.py`(`_has_same_settings` で説明も比較)
- `api/request_parsing.py`(`_SETTING_FIELDS`、`_to_settings`)、`api/responses.py`(`_source_body`)
- `sources/__init__.py`(必要な場合のみ)、`apps/crawler/README.md`(`loreley-sources` の項目数「9 項目」と既存環境への反映)
- テスト: `apps/crawler/tests/sources/`、`tests/api/`

Admin API(`apps/api/src/loreley_api/`):
- `admin/base/constants.py`、`admin/schemas/sources.py`、`admin/schemas/common.py`
- `admin/services/source_commands.py`、`admin/services/crawler_responses.py`
- `infrastructure/crawler_client/client.py`・`payloads.py`
- `admin/derivation/settings_view.py`、`admin/crawler_mapping/table.py`
- EP-02 応答を組み立てる services(`read_source_settings` の呼び出し元を追う)
- テスト: `apps/api/tests/admin/`、`tests/infrastructure/crawler_client/test_payloads.py`、`tests/fakes/fake_crawler_client.py`

Web(`apps/web/`):
- 生成物: `openapi/admin-v1.json`、`src/admin/api/generated/*`(`npm run gen:api`。手編集しない)
- `src/admin/features/sources/form/`(`sourceFormModel.ts`・`rules.ts`・`toRequest.ts`・`fromSettings.ts`・`fieldMap.ts`・`fieldIds.ts`・`serverErrors.ts`)、`src/admin/lib/validation/limits.ts`
- `components/SourceForm.vue`・`SourceFormAlerts.vue`・`SourceSettingsCard.vue`、`models/settingsView.ts`、`useSourceForm.ts`(必要なら)
- テスト: 上記の各 `*.test.ts`、`pages/SourceCreatePage.test.ts`・`SourceEditPage.test.ts`、`tests/support/fixtures/sources.ts`、`tests/e2e/sourceForm.spec.ts`

結合テスト:
- `tests/integration/crawler/test_01_startup.py`(マッピング検査と、strict 旧定義への init 再実行テスト。jobs の既存テストに倣う)、`test_10_source_registration.py`
- `tests/integration/api/test_10_sources.py`

設計書(すべて新しい版で作成):
- PD v0.20(4.5 `list_sources`、4.6 Admin View)
- SD v0.9(§5.1 `GET /api/sources`、§5.3 `list_sources`。「名前」→`source_id`)
- crawler-architecture v0.5、crawler-api v0.5、crawler-module-structure v0.6
- admin-api v0.2、admin-api-architecture v0.2
- ui-admin-functions v0.2、ui-admin-frontend-architecture v0.3、ui-admin-frontend-module-structure v0.3
- ui-design: `admin/sources-v0.2.md`、`mockups/admin-sources-detail-v0.2.html`(S2・S3・S4 のモックの所在はデザイナーが確認)
- 対象外: `crawler-design-decisions-v0.4.md`、`api-base-design-v0.1.md`、`admin-view-v0.1.md`、Indexer 文書。ただし文書フェーズ冒頭に `schedule_cron` 等を列挙する箇所を最新版から grep し、説明も列挙すべき箇所が見つかれば対象に加えて記録する。
- 版番号はプラン時点の想定。実際は各文書の最新版 +1 とする。

## 4. 実装フェーズ

**フェーズ 0(準備)**: 実装開始時点の HEAD の SHA を作業記録に残す(レビューの比較基準)。プラン作成時点の HEAD は `1c1dccc`。

**フェーズ 1: UI デザイン**(`web-ui-designer`。フェーズ 2・3 と並行可)
- `sources-v0.2.md`(S2 の「説明」行、S3・S4 の入力欄の位置・ラベル・ヘルプ・カウンタ・エラー文言・未設定表示・読めない説明の扱いと警告文)とモック v0.2 を作る。2 章の初期案を出発点とし、新機能は足さない。
- **配置と文言はメインエージェントがユーザーの承認を取ってからフェーズ 4 に進む。**

**フェーズ 2: Store と Crawler**(`code-implementer`)
1. `sources.json` に項目追加、`init-indices.sh` に `extend_mapping` 追加とコメント修正。
2. `records.py`・`validation.py`・`request_parsing.py`・`responses.py`・`source_store.py` を変更。
3. 単体テスト: 説明あり/省略/null/型違い(`type`)/孤立サロゲート(`format`)、旧レコードの null 読み、型違い保存値の malformed、説明だけ違う登録が 409・同じなら 200、説明だけ変えた更新は書き込み・同じなら Unchanged、応答本文に説明、`settings_snapshot` に説明が入らないこと。
4. `apps/crawler/README.md` を修正。
- 検証(`apps/crawler`): `uv run pytest`、`uv run ruff check`、`uv run ruff format --check`、`sh -n infra/opensearch/init-indices.sh`。

**フェーズ 3: Admin API と OpenAPI**(`code-implementer`。フェーズ 2 の契約に依存)
1. 3 章のファイルを 2 章のとおりに変更。
2. 単体テスト: 前後空白除去(全角空白・改行含む)、空白だけ→null、1,000 文字ちょうどは通り 1,001 は `range`(サロゲートペアで確認)、中の改行は保持、非文字列は `type`、Crawler への本文に常に `description`(null 含む)、Crawler の 400(`description`)の写像、EP-02 の 4 通り(キー無し/null/文字列/型違い→`unavailable.description=malformed`)、EP-03・04 応答に説明、EP-01 の行に `description` が無いこと。
3. `apps/web` で `npm run gen:api` を実行し生成物を更新。
- 検証: `apps/api` で `uv run pytest`、`ruff check`、`ruff format --check`。`apps/web` で `npm run gen:api:check`、`npm run typecheck`。

**フェーズ 4: Web(Admin View)**(`code-implementer`。フェーズ 1 の承認とフェーズ 3 の生成型に依存)
1. フォーム(モデル・初期値・上限検証・`toRequest`(trim・空は null・常に明示)・`fromSettings`・`fieldMap`・`fieldIds`・`serverErrors`(`range` は上限文言、`type`/`format` は形式文言)・`SourceForm.vue`・`SourceFormAlerts.vue`)。
2. S2: `settingsView.ts` の行と `SourceSettingsCard.vue` の改行保持表示。
3. テスト: 登録・編集の往復、上限超過のクライアントエラー、サーバー `description` エラーの表示、S2 で改行保持・HTML 非解釈(`<b>` 等で確認)、「未設定」表示、読めないときの表示、フィクスチャ追加。
- 検証(`apps/web`): `npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check && npm run build && npm run test && npm run test:e2e`(E2E はポート 15173、約 18 分)。

**フェーズ 5: 結合テスト**(`code-implementer`。フェーズ 2〜4 に依存)
1. 3 章の結合テストを追加・更新。特に、旧定義(strict・`description` 無し)の `loreley-sources` に init を再実行すると `description` が `text`・`index: false` で追加され、説明つき書き込みが通ること。
2. 実行: `scripts/run-crawler-integration-test.sh`、`scripts/run-api-integration-test.sh`(ポート 9200・8000・8001)。別プロジェクトの Fess が 9200 を使っていることがあるので、他のコンテナは勝手に止めず、止められないときはユーザーに確認する。
- 依頼文に、`rm`・`cp` は `/bin/rm -f`・`/bin/cp -f` で実行すること、完了後に起動したプロセス・コンテナの停止を `ps` 等で確認することを書く。

**フェーズ 6: 設計書の更新**(`document-writer`。フェーズ 2〜4 の確定仕様に依存。(a) Crawler と infra、(b) PD・SD・Admin API・UI 機能・フロントエンド の 2 回に分けてよい)
- 3 章の設計書一覧を新しい版で作成。各文書冒頭に改訂の記録(理由・出典・変更節・新 ID)。関連文書の参照を新しい版に直す。SD §5.3 の修正を含める。
- 検証: リンク・参照先の版を grep、実装との突き合わせ。

## 5. テスト方針

- 単体: Crawler(検証・読み戻し・比較・応答)、Admin API(正規化・上限・送信・写像・読み方・応答)、Web(純関数・コンポーネント・S2 行)。境界値は 1,000/1,001 コードポイント、サロゲートペア、空白だけ、改行含み、`<script>` 等の HTML 含み。
- 後方互換: 説明無しの保存値(Crawler・Admin API)、旧マッピングの索引(結合)。
- 契約: `gen:api:check`。
- E2E: S3・S4・S2 の往復。
- 結合: 実 OpenSearch でのマッピングと `extend_mapping`、Crawler・Admin API の往復。
- リグレッション: 既存テスト全通過、EP-01 応答不変、`settings_snapshot` が 6 項目のまま。

## 6. レビューフェーズ

比較基準: フェーズ 0 の SHA との差分。渡す文脈: 0000・0001・本プラン・各フェーズの作業記録。対象ファイルは依頼ごとにパス一覧で明示する。

1. `code-reviewer` と `test-reviewer`(並列): 対象は `infra/opensearch/`、`apps/crawler/`、`apps/api/`、`apps/web/`(生成物は差分確認のみ)、`tests/integration/`。観点: 検証分担と全置換の整合、後方互換、strict マッピング反映漏れ、XSS、境界値テストの十分さ。
2. `web-ui-reviewer`: 対象は S2・S3・S4。メインエージェントが先に独立したテスト環境を起動し、確認用データソースを用意して URL を渡す。変更操作はテスト用データソースの登録・編集のみ可。クロール実行・削除は不可。`sources-v0.2.md` と照合。
3. `document-reviewer`: フェーズ 1・6 の新版の設計書・UI デザイン文書・モック。観点: 旧版との差分、実装との一致、版の参照、決定区分の書き方。

## 7. レビュー指摘への対応

- Critical / Important: 該当フェーズの担当が修正し、そのフェーズの検証を再実行、同じレビュアーで再レビュー。解消するまでレビューフェーズを完了としない。
- Suggestion / Nitpick: メインエージェントが対応可否を判断し、理由を作業記録に残す。要件にない機能追加になる指摘は対応しない。

## 8. タスクレビューフェーズ

含める(実装フェーズが複数あり、複数セッションにまたがる見込みのため)。6 章のレビュー完了後、作業記録と STATUS.md が最新になってから `task-reviewer` に `agent_tasks/20261202_add_datasource_description/` 配下すべてを渡す。Critical / Important は該当工程に差し戻して修正し再レビュー。Suggestion / Nitpick は判断を作業記録に残す。

## 9. リスクと対策

| リスク | 対策 |
| --- | --- |
| 既存環境の `loreley-sources` は strict で `description` が無く、説明つき登録・更新が 500 になる | `init-indices.sh` に `extend_mapping` を追加、結合テストで旧定義からの拡張を確認。README・設計書に「既存環境では `opensearch-init` を再実行する」と記載 |
| Admin API と Web で文字数の数え方・空白除去が食い違う | サーバー(Python の `len`・`strip`)を正とし、Web はコードポイントで数える。食い違ってもサーバーの 400 が入力欄に出る。境界テストで確認 |
| 説明の保存値が形式不正だとクロールが `config_invalid` で失敗 | Crawler だけが書くので通常は起きない(既存項目と同じ fail-closed)。設計書に明記 |
| 全置換なので、説明を送らない古いクライアントが説明を消す | 画面・Admin API→Crawler は常に送信。仕様として設計書に明記 |
| XSS | Vue の補間のみ(`v-html` 不使用)。テストとレビューで確認 |

ロールバック: アプリはコミット単位で戻せる。追加したマッピング項目は消せないが、`index: false` の text で、旧版は書かず読みは `get` なので残っても害はない。

## 10. 未解決事項

- S3・S4・S2 の配置と文言、読めない説明の警告文は、フェーズ 1 のデザインでユーザー承認が必要。
- 対象外とした設計書に項目列挙が残っていないかは、フェーズ 6 冒頭の grep で確認する。
