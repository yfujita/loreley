# 0002 作業プラン: 実バックエンドに接続した Admin View のスモークテスト

planner が作成した(2026-12-08)。ユーザーの承認待ち。

## 目的とゴール

実ブラウザ(Chromium)から web(Nginx)→ api → crawler / indexer → OpenSearch までをつないだ状態を確かめるスモークテストを 8 件追加する。繰り返し実行できる形にする(Issue #75。#41 の手動確認の代わり)。

完了条件(受け入れ基準。0001 の完了条件と同じ):

- [ ] 8 件のスモークテストを追加し、ローカルのスクリプトと PR の CI の両方で成功する
- [ ] 既存のモック E2E と API 結合テストを維持し、どちらも成功する
- [ ] `ci-result` が新ジョブを含めて成功し、CI スクリプトの単体テストも成功する
- [ ] 「設計で決めること」の 3 項目を記録している(0001)。このプランで決めた事項も記録している
- [ ] 実行方法を文書に書いている

## 確定事項・前提

### 確定事項(0001。ユーザー回答)

- **対象**: 8 件。ロックの解放と本文の上限(413)は対象外。
- **実行環境**: 結合テストの基盤(`scripts/lib/it-common.sh`)を流用した新しいスクリプトで、pytest の代わりに Playwright を実行する。
  - プロジェクト名 `loreley-it`、固定ポート 9200・8000・8001・8080・8090、排他ロック `loreley-it.lock`、事前確認、後始末を引き継ぐ。
  - ブラウザの接続先は `http://127.0.0.1:8090/admin/`。スタックは実行のたびに作り直す(`down -v`)。
- **テストコードの分離**: モック E2E とは Playwright の設定・置き場所・fixture を分ける。`guardUnmockedApi` と dev サーバー(15173)は使わない。`tests/e2e` と CI の 4 シャードには混ぜない。
- **CI**: PR の CI に新ジョブを追加し、`ci-result` の判定に含める。定期実行と手動実行でも動かす。
  - 失敗時は trace と compose のログを成果物に残す。
  - タイムアウトは既存の結合テストのジョブ(45 分)と同程度。リトライは CI でだけ `retries: 2`。
- **データの注入**: しない。準備に Admin API・UI を使うのは可。OpenSearch への直接書き込みは不可。
- **ブラウザ**: chromium(Desktop Chrome)のみ。
- **変更しないもの**: プロダクトのコード。不具合が見つかったら別 Issue にする。

### このプランで決めた事項

| 項目 | 決定 | 理由 |
| --- | --- | --- |
| compose の上書き設定 | **専用にする**: `tests/integration/admin-real-backend/compose.test.yaml` | api 用の上書きは、ロックを持つ時間を観測するために Crawler のポーリング間隔を 10 秒にしている。スモークには不要で、クロールが遅くなる。共用すると、api IT 側の調整がスモークを壊し、CI の実行条件も絡む。重複は約 30 行で許容できる |
| スクリプト | `scripts/run-admin-real-backend-test.sh` | 既存の `run-<x>-integration-test.sh`(pytest)と区別するため。「smoke」はモックの `tests/e2e/admin/smoke/` と紛らわしいので使わない |
| テストの置き場所 | spec は `apps/web/tests/real-backend/admin/`、fixture・ヘルパーは `apps/web/tests/real-backend/support/` | `tests/e2e`(モックの `testDir`)と `tests/support/` から分ける。`tests/**/*.ts` なので、ESLint の tests ゾーン(`apps/web/eslint.config.js:42`)と型検査(`tsconfig.test.json`)にそのまま入る |
| Playwright の設定 | `apps/web/tests/real-backend/playwright.config.ts`(実行は `-c` で指定) | `apps/web` 直下に置くと `tsconfig.node.json` の include と Dockerfile の COPY(`apps/web/Dockerfile:36`)に追加が要る。`tests/` の下ならどちらも変えずに済む(Dockerfile は `tests` を丸ごと COPY する。`:38`)。npm script は足さない(`package.json` を変えない) |
| 出力先 | trace は `apps/web/test-results/real-backend/`、HTML レポートは `apps/web/playwright-report/real-backend/` | `apps/web/.gitignore` で除外済み。`.dockerignore` はルート直下だけを除外するので、`tests/` の下に出すとビルドコンテキストに入ってしまう |
| 文書データ | 実行時に fixture が生成する(コミットしない)。置き場所は `tests/integration/admin-real-backend/data/<source_id>/` | 権限 000 のファイルは git で扱えない。`.gitignore` の `tests/integration/*/data/`・`results/` がそのまま効く(`.gitignore:10-16`) |
| 実行方法の文書 | 正本は `apps/web/README.md` の新しい節「実バックエンドのスモークテスト」。ルート `README.md` の「CI」の表から参照する | テストと Playwright のコマンドは `apps/web` にある。CI の表はルート README が正本 |
| CI のジョブ名と出力キー | ジョブは `admin-real-backend`。`changes` の出力キーと `Selection` のフィールドは `admin_real_backend` | — |
| `ci_changes.py` の実行条件 | 下の「`ci_changes.py` の規則」の表のとおり | たたき台(api 結合テストと同じ条件+スモーク自体の変更)をもとに、api IT 専用のファイルは除いた |

### 前提(慣習的なデフォルトとして置いた仮定)

- **文書一覧の「3 タブ」の解釈**: X1 のタブはスキップ・抽出失敗・上限超過・要約未生成の 4 つ(admin-api-v0.6 6.1。ui-admin-functions-v0.4 3.4)。0001 の「3 タブ(登録・スキップ・上限超過)」を次のように満たす。
  - 実データで確認する 3 タブ: スキップ・抽出失敗・上限超過
  - 登録された文書: 登録文書数(`document_count`)で確認する
  - 要約未生成: 0 件の空状態を確認する(LLM が未実装で作れないため)
- **誤接続の防止**: Playwright の設定は、スクリプトが付ける環境変数(`LORELEY_REAL_BACKEND_BASE_URL`・`LORELEY_REAL_BACKEND_DOCUMENTS_DIR`・`LORELEY_REAL_BACKEND_CRON_TIMEZONE`)がないと即座にエラーで止める。`--keep` で残したスタックに直接 Playwright を実行する手順は文書に書く。
- **並列実行**: `workers: 1`、`fullyParallel: false`(Crawler の Job Runner は直列。テスト同士の干渉を避ける)。
- **データの分離**: テストごとに一意な `source_id`(接頭辞+時刻+乱数)と、データソースごとのサブディレクトリを使う。リトライで再実行しても衝突しない。
- **Admin API の呼び出し**: 準備と期待値の取得は Playwright の `request`(APIRequestContext)で web 経由(`http://127.0.0.1:8090/api/admin/v1/...`)で行う(テストのゾーンでは `fetch` が禁止。`eslint.config.js:334-344`)。
- **未捕捉の例外**: 共通の fixture でページの `pageerror` を集め、各テストの終了時に 0 件であることを確かめる。console の error は見ない(テスト 7 の 404 などで出るため)。
- **it-common.sh は変えない**: 変数 `pytest_cmd` に Playwright のコマンドを入れて使う。ログ名(`pytest-*.log`)と失敗時の文言に「pytest」が残るのは許容し、作業記録に残す。

### 調査フェーズを置かない理由

- 外部の事実に依存する判断は、Docker Desktop(macOS)の bind mount で権限 000 のファイルが読めなくなるかどうかだけ。手元の実機で直接確かめられるので、Web 調査ではなく実機の検証(フェーズ 2)で決める。
- Playwright 1.65.1 の機能(`-c`・`test.use({ timezoneId })`・worker スコープの fixture・`outputDir`)は既存の使い方の範囲。

## 影響範囲

### 追加するファイル

- `scripts/run-admin-real-backend-test.sh`
  - `scripts/run-api-integration-test.sh` と同じ形にする。固定値の export(ポート 5 つ・索引名・`LORELEY_CRON_TIMEZONE=Asia/Tokyo`)、`IT_*` 変数、`parse_common_args`、`run_integration_test` を使う。
  - `IT_REQUIRE_UV=false`。
  - `pytest_cmd` は、`apps/web` をカレントにして `npx playwright test -c tests/real-backend/playwright.config.ts` を実行する。引数はそのまま渡す。
  - 独自の事前確認として、ロックを取る前に `npx` と `apps/web/node_modules/.bin/playwright` があることを確かめる。
  - `LORELEY_REAL_BACKEND_*` を export する。
- `tests/integration/admin-real-backend/compose.test.yaml`
  - 原本の上限 65,536 を 3 か所(Indexer・Crawler・Crawler が検査に使う Indexer の値)。YAML アンカーで 1 か所に定義する。
  - Crawler のポーリング間隔は初期値 2 秒、Job Runner の走査間隔は 1 秒、ポーリングの上限は 120 秒。値はフェーズ 2 の実測で確定する。
  - crawler・api・web の healthcheck の間隔は 3 秒。
  - api(8080)と crawler(8001)を診断用に 127.0.0.1 へ publish する(固定ポート 5 つを引き継ぐため)。
  - 冒頭のコメントに、どの値をテストが前提にしているかを書く。
- `apps/web/tests/real-backend/playwright.config.ts`
  - `testDir: './admin'`、`workers: 1`、`fullyParallel: false`
  - `retries: process.env.CI ? 2 : 0`、`forbidOnly: Boolean(process.env.CI)`
  - `use.baseURL` は環境変数から読む。`timezoneId: 'Asia/Tokyo'`、`trace: 'retain-on-failure'`
  - `outputDir: '../../test-results/real-backend'`
  - reporter は list と html(`../../playwright-report/real-backend`、`open: 'never'`)
  - `webServer` と `globalSetup` は置かない。test の timeout は 90 秒。
  - 環境変数がなければ throw する。
- `apps/web/tests/real-backend/support/`
  - `realBackendTest.ts`: `base.extend`。`pageerror` の収集、worker スコープの `adminApi`(APIRequestContext)、worker スコープの `crawledSource`
  - `adminApi.ts`: EP-03・06・10・11 などの最小限の呼び出しと、ジョブの終了待ち(上限つきのポーリング)
  - `documentsDir.ts`: データソースごとのディレクトリの作成(755)、ファイルの書き込み(644 と 000)
  - `seedDocuments.ts`: 準備用文書データの定義
  - `ids.ts`: 一意な `source_id` の生成
- `apps/web/tests/real-backend/admin/` の spec 8 本
  - `dashboard.spec.ts`・`sources.spec.ts`・`crawl.spec.ts`・`jobDetail.spec.ts`・`documents.spec.ts`・`opensearch.spec.ts`・`apiErrors.spec.ts`・`timezone.spec.ts`

### 変更するファイル

- **`.github/workflows/ci.yml`**
  - `changes` の outputs に `admin_real_backend` を足す(`:34-42`)。
  - 新ジョブ `admin-real-backend` を `it` の後ろに追加する(参考: `:162-203`、`:274-316`)。
    - checkout、`sysctl vm.max_map_count`
    - setup-node(`.nvmrc`・npm キャッシュ)と `apps/web` の `npm ci`
    - Playwright の版の取得、ブラウザのキャッシュ、install・install-deps(e2e と同じ手順)
    - `set -o pipefail; scripts/run-admin-real-backend-test.sh 2>&1 | tee admin-real-backend.log`
    - `if: failure() || cancelled()` で成果物 `admin-real-backend-logs` をアップロード(`admin-real-backend.log`、`apps/web/test-results/real-backend/`、`apps/web/playwright-report/real-backend/`、`tests/integration/admin-real-backend/results/`。保存 14 日、`overwrite: true`)
    - `timeout-minutes: 45`。matrix は使わない。
  - `ci-result` の `needs` に追加する(`:322`)。
- **`.github/scripts/ci_changes.py`**: `Selection` に `admin_real_backend: bool` と `union`(`:38-59`)、`RUN_ALL`(`:69-77`)、`format_outputs`(`:270-283`)、`RULES`(`:98-146`)
- **`.github/scripts/ci_result.py`**: `EXPECTED_JOBS` に `admin-real-backend`(`:26-35`)、`required_jobs` に `_read_boolean(..., "admin_real_backend")`(`:118-135`)
- **`.github/scripts/test_ci_changes.py`・`test_ci_result.py`・`test_ci_workflow.py`**: 新しい規則、出力キー、必須の判定、ジョブの配線のテスト
- **`README.md`(ルート)の「CI」**: 依存関係の表(`:112-126`)、ジョブの表(`:139-149`)、成果物の表(`:202-208`。「3 種類」→「4 種類」)、ローカルでの再現の表(`:216-222`)。必要なら所要時間(`:233-`)に実測値。
- **`apps/web/README.md`**: 新しい節「実バックエンドのスモークテスト」。「テスト」の Playwright の項(`:61`)に「`tests/e2e` はモック」と明記。「E2E の実行範囲」の表(`:110-127`)に `tests/real-backend/**` の行。ディレクトリ構成(`:179-185`)に追記。
- **`.claude/rules/e2e-testing.md`**: 構成の節に「`tests/real-backend/` はモック E2E とは別(実行は `apps/web/README.md` の該当節)」を 1 行。

### `ci_changes.py` の規則(変更後)

上から順に当てはめ、最初に当たった規則だけを使う(first-match)。太字が今回の変更。

| 優先 | パス | 実行するもの |
| --- | --- | --- |
| 1 | `.github/.*` | 全件(新ジョブを含む) |
| 2 | `apps/web/.*\.md` | web だけ(変更なし) |
| 3 | **`apps/web/tests/real-backend/.*`(新設。`apps/web/.*` より前に置く)** | **web と admin_real_backend**。モック E2E・openapi・it(api) は実行しない |
| 3 | `apps/indexer/.*`・`apps/crawler/.*`・`apps/api/.*`・`apps/web/.*` | 既存の選択に **admin_real_backend を追加** |
| 3 | `tests/integration/(indexer\|crawler\|api)/.*` | 変更なし(スモークは実行しない) |
| 3 | **`tests/integration/admin-real-backend/.*`(新設)** | **admin_real_backend だけ** |
| 3 | `deploy/compose/.*`・`scripts/lib/.*`・`infra/opensearch/.*` | 既存の選択に **admin_real_backend を追加** |
| 3 | **`scripts/run-admin-real-backend-test\.sh`(新設)** | **admin_real_backend だけ** |
| 4・5 | それ以外 | 変更なし |

### 変更しないもの

- プロダクトのコード(`apps/*/src`、Dockerfile、nginx)
- `deploy/compose/compose.yaml`、`scripts/lib/it-common.sh`、`tests/integration/api/**`
- `apps/web/playwright.config.ts`、`tests/e2e/**`、`tests/support/**`

## 準備用文書データ

上限は 64 KiB(65,536 バイト。上書き設定で指定)。

### 共有 fixture `crawledSource` のデータ

worker スコープで、遅延して 1 回だけ作る。データソースの登録とクロールは Admin API で行う。

| ファイル | 内容 | 期待する結果 |
| --- | --- | --- |
| `note-1.md`・`note-2.md` | 通常の Markdown(見出しと本文)。644 | 登録(抽出成功) |
| `broken.pdf` | `This is not a PDF file` という文字列。644 | 登録されるが抽出失敗(`extract_failed`) |
| `big.txt` | `x` × 70,000 バイト。644 | 上限超過。Crawler が検出する(`detected_by=crawler`。`fetch_stage.py:71-75`) |
| `locked.md` | 通常の Markdown。**権限 000** | スキップ(`stage=fetch`・`fetch_permission_denied`・`existence=new`) |

- 期待する EP-10 の `registration`: `enumerated_count=5`・`created_count=3`・`oversize_count=1`・`error_count=1`・`skipped_count=1`
- ジョブの状態: `partially_succeeded`(`apps/crawler/src/loreley_crawler/crawl/executor.py:149`)
- EP-11 の `tab_counts`: `skipped=1`・`extract_failed=1`・`oversize=1`・`summary_pending=0`、`document_count=3`

注入なしでスキップを作る現実的な手段は、Crawler(uid 10001)が読めない権限 000 のファイルだけ(`apps/crawler/src/loreley_crawler/connectors/filesystem/errors.py:40,81`)。壊れたリンクは列挙で無視され(`enumeration.py:159-178`)、Indexer の `document_rejected` は Crawler が送信前に置換するため起きない。既存の API 結合テストは「macOS の bind mount では権限エラーを確実に作れない」としてスキップ記録を直接書き込んでいる(`tests/integration/api/test_40_documents.py:24-26`)。このためフェーズ 2 とゲート G1 で扱う。

### テスト 3 用のデータ

`ok-1.md`・`ok-2.md`(644)だけ。クロールは `succeeded` で終わる。

### 運用

- データソースの `connector_config.root` は `/data/documents/<source_id>`(コンテナ内)。
- ホスト側は `LORELEY_REAL_BACKEND_DOCUMENTS_DIR/<source_id>/`。fixture が 755 で作り、ファイルは明示的に chmod する(umask に依存しない)。
- 後始末はスクリプトの `rm -rf`。ディレクトリはホストの利用者が書けるので、権限 000 のファイルも消せる。

## 8 件のテストの手順と期待値

共通事項:

- fixture は `realBackendTest.ts`。
- API に依存する期待値は、テストの中で Admin API から独立に取得して突き合わせる。
- 画面の文言とセレクタは、実装担当が根拠の文書と既存のモック E2E(`tests/e2e/admin/<機能>/`)で確認して使う。
- 待つときは、上限つきの `expect` か `expect.poll` を使う。

### 1. `dashboard.spec.ts`: ダッシュボードで全コンポーネントが正常と表示される

- **手順**: `./`(D1)を開く。全タイルが「正常」になるまで「更新」を押しながら最大 60 秒待つ(起動直後は一時的に「異常」に見えることがある。`deploy/compose/compose.yaml:13`)。
- **期待値**: crawler・indexer・opensearch・api・web の 5 タイルが「正常」で、3 行目が「応答しています …」。任意のコンテナ(opensearch-dashboards など)は「未設定」(「設定されていません(任意)。」)か非表示(dashboard-v0.1 の規定に従う)。「判定不能」と「異常」が 0 件。
- **根拠**: ui-admin-functions-v0.4 3.8(AF-18)、dashboard-v0.2 3.3、admin-api-v0.6 8.1(EP-13。web は api が `http://web:80/admin/` の 200 で判定)。

### 2. `sources.spec.ts`: データソースを UI から登録し、編集する

- **手順**: S3 で一意な `source_id`、`file_system`、root、TTL、しきい値、最小件数、説明、`schedule_cron` 空を入力して保存 → S2 への遷移を確認 → S4 で説明を変え、`schedule_cron` に `0 3 * * *` を入れて保存。
- **期待値**: 登録後の S2 に入力値が表示される。編集後の S2 に新しい説明と cron が表示され、「実行周期」の補足に `Asia/Tokyo` が出る。EP-02 で読んだ値が画面の入力値と一致する。S1 の一覧にその行がある。
- **根拠**: ui-admin-functions-v0.4 3.1(AF-1・AF-2)、sources-v0.1〜v0.3(S2〜S4)、admin-api-v0.6 3.2〜3.4(EP-02〜04)、admin-view-v0.3 7.2。

### 3. `crawl.spec.ts`: UI からクロールを起動し、完了まで確認する

- **手順**: Admin API でデータソースを登録し `ok-*.md` を置く → S2 の「クロールを実行」(DLG-1)で起動 → J2 の自動更新で終わるまで待つ(上限約 90 秒。`test.setTimeout(150_000)`)。
- **期待値**: 起動後に J2 に遷移できる。状態が「実行待ち」か「実行中」から「成功」になる。S2 の「最終クロール」が「成功」。EP-10 の `status=succeeded` と一致する。
- **根拠**: ui-admin-functions-v0.4 3.2(AF-3)・3.3(AF-8)、jobs-v0.2 2.12、admin-api-v0.6 4.1(EP-06)・5.2(EP-10)。

### 4. `jobDetail.spec.ts`: ジョブ詳細が表示される

- **手順**: `crawledSource` のジョブの J2 を開く。
- **期待値**: 種別がクロール、起動が手動、状態が「一部成功」。登録結果に列挙 5・新規 3・スキップ 1・上限超過 1・エラー 1 が表示され、EP-10 の `registration` と一致する。開始・終了の日時が表示される。登録結果から X1 へのリンクがある。
- **根拠**: ui-admin-functions-v0.4 3.3(AF-8・AF-9)、jobs-v0.2 2.4・2.8、admin-api-v0.6 5.2。

### 5. `documents.spec.ts`: 文書一覧の 3 タブが実データで表示される(EP-11 の行型ごとの検証を兼ねる)

- **手順**: `crawledSource` の X1 を開き、スキップ・抽出失敗・上限超過・要約未生成の各タブを開く。EP-11 の応答も `page.waitForResponse` で取得する。
- **期待値**:
  - タブの件数が 1・1・1・0。
  - スキップ: `locked.md` の行。段階「取得」、理由 `fetch_permission_denied…`、試行回数、日時、「新規」、直近ジョブへのリンク。
  - 抽出失敗: `broken.pdf` の行(MIME `application/pdf`、サイズ、日時)。
  - 上限超過: `big.txt` の行(検出した側が Crawler、サイズ 70,000、日時、直近ジョブ)。
  - 要約未生成: 0 件の空状態。
  - 各タブで「想定外の応答」の表示(documents-v0.2 8.4)が出ない。`pageerror` は 0 件。登録文書数 3 が表示される。
- **根拠**: ui-admin-functions-v0.4 3.4(AF-11〜14)、documents-v0.1・v0.2(5 章・8.1・8.4・12 章)、admin-api-v0.6 6.1。

### 6. `opensearch.spec.ts`: OpenSearch 画面の表示と、簡単なリクエストの送信

- **手順**: O1 の「クラスタ状態」タブを開く → 「リクエスト送信」タブで `GET`・`/_cluster/health` を送信。
- **期待値**: クラスタの状態(green か yellow)が表示される。インデックスの一覧に `loreley-jobs`・`loreley-sources` などが出る。送信結果のステータスが 200 で、本文に `"cluster_name"` を含む。切り詰めの注記が出ない。
- **根拠**: ui-admin-functions-v0.4 3.7(AF-17)、opensearch-v0.2・v0.3 3.3・4 章、admin-api-v0.6 7.1(EP-12)・7.2(EP-15)。

### 7. `apiErrors.spec.ts`: 実 API のエラー応答が表示される

1 件のテストの中で `test.step` を使って確認する。

- **(a) 存在しないジョブ**: `jobs/<存在しない ID>` で J2 に「見つからない」状態。応答は 404 `job_not_found`(admin-api-v0.6 2.3・5.2、jobs-v0.2 2.3)。
- **(b) 存在しないデータソース**: `sources/<存在しない ID>` で S2 に「見つからない」状態。応答は 404(admin-api-v0.6 3.2)。
- **(c) 識別子の重複**: Admin API で登録済みの `source_id` を S3 から登録 → 409 `source_already_exists` の表示(admin-api-v0.6 3.3、1.4)。
- **(d) 入力の不正**: フロントの検証は通るが API の検証で拒否される入力(候補: `61 * * * *`)で S3 から登録 → 400 の項目別エラーが該当の項目に出る(admin-api-v0.6 2.4・2.5)。`page.waitForResponse` で実際に 400 が返ったことも確かめる。

### 8. `timezone.spec.ts`: ブラウザのタイムゾーンを cron のタイムゾーンと変えたときの日時表示(FARC-U-19)

- **設定**: `test.use({ timezoneId: 'America/New_York' })`(Asia/Tokyo とも CI 既定の UTC とも違う値)。
- **手順**: `crawledSource` のジョブの J2 と、S1 と S2 を開く。
- **期待値**:
  - J2 の開始日時の `<time datetime>` が EP-10 の値と一致する。
  - 表示文字列は、テストが `Intl.DateTimeFormat`(`timeZone: 'America/New_York'`)で独立に組み立てた `YYYY-MM-DD HH:mm(:ss)` と一致する(製品の `datetime.ts` は使わない)。Asia/Tokyo で組み立てた文字列とは一致しない。
  - 日時の近くにタイムゾーンの略称や追加の表示がない。J2 の本文に `Asia/Tokyo` と `JST` が含まれない。
  - S1 の説明文に「実行周期の時刻は Asia/Tokyo(Crawler の設定)で解釈されます。」が出る。S2 の「実行周期」の補足に `Asia/Tokyo` が出る。
- **根拠**: api-base-design-v0.6 の HO-33、design-system-v0.2 4.9、admin-view-v0.3 7.2。

## 実装フェーズ

実装は `code-implementer` が担当する。依頼文に必ず入れること:

- タスク名と読むファイル(`STATUS.md`・`0000`・`0001`・本プラン)
- 作業記録と `STATUS.md` を書かないこと
- `rm`・`cp` は `/bin/rm -f`・`/bin/cp -f` で使うこと
- ポート 9200 などが使用中のときは止めずに報告すること。他のコンテナを止めないこと
- 完了後に、起動したプロセスやスタックが残っていないことを `ps` と `docker ps` で確認すること

### フェーズ 0: 準備(メインエージェント)

- 開始時のコミット SHA を作業記録に残す(レビューの比較基準)。
- 既存のモック E2E の件数を `cd apps/web && npx playwright test --list` で控える。

### フェーズ 1: 実行環境とテスト 1(依存: なし)

- **作るもの**: compose の上書き設定、スクリプト、Playwright の設定、`realBackendTest.ts`(`pageerror` の収集と環境変数の検査)と `adminApi.ts` の骨組み、`dashboard.spec.ts`
- **検証**:
  - `bash -n` と `shellcheck`(入っていれば)、`--help`
  - 環境変数なしで `npx playwright test -c tests/real-backend/playwright.config.ts --list` が分かりやすいエラーで止まること
  - `apps/web` で `npm run lint`・`format:check`・`build`・`test`
  - スクリプトの通し実行でテスト 1 が成功し、終了後に `loreley-it` のコンテナ・ボリューム・`data/`・ロックが残っていないこと
  - モック E2E の `--list` の件数がフェーズ 0 と同じこと

### フェーズ 2: スキップの作成と、クロールの所要時間の実機検証(依存: フェーズ 1)

- **手順**: `--keep` でスタックを残す → `data/<id>/` に準備用文書データを置く(`locked.md` は権限 000)→ web 経由の Admin API(curl)でデータソースの登録とクロール → EP-10 の `registration`・EP-11 の `tab_counts`・所要時間を記録 → スクリプトが表示する手順で後始末。
- **分岐**: `skipped_count=1` なら計画どおり。ならなければゲート G1 へ。
- **ポーリング間隔の確定**: 実測をもとに上書き設定の値とテストの待ち時間の上限を確定する。
- 作業記録に実測値と環境(Docker Desktop の版、ファイル共有の方式)を残す。

### ゲート G1: 結果を見て、プランを確定・見直す

macOS でスキップを作れなかったときだけユーザーに確認する。

- **推奨案**: スキップを作る部分は Linux でだけ実行する。fixture が `process.platform` で権限 000 のファイルを置くかを決め、テスト 4・5 の期待値もそれに合わせる。CI では環境変数(例 `LORELEY_REAL_BACKEND_REQUIRE_SKIP=1`)で必須にし、黙って飛ばさない。
- **代替案 1**: スキップのタブを対象から外す。
- **代替案 2**: ローカルでも Linux の Docker 環境(VM など)での実行を必須にする。

CI(Linux)で実際にスキップを作れるかは PR で初めて確定する。作れなかったときもこのゲートに戻る。

### フェーズ 3: fixture とテスト 2〜5(依存: フェーズ 2・G1)

- **作るもの**: `documentsDir.ts`・`seedDocuments.ts`・`ids.ts`・`adminApi.ts`(ジョブの終了待ちを含む)、`crawledSource` fixture、spec 4 本
- **検証**: lint・format・build・test。スクリプトで 5 件を実行して成功。引数(`-g` か spec のパス)で 1 件に絞って実行できること。

### フェーズ 4: テスト 6〜8(依存: フェーズ 3)

- **作るもの**: spec 3 本
- **検証**: スクリプトで 8 件が成功。安定性の確認として連続 3 回実行し 3 回とも成功(ローカルはリトライなし)。各回の所要時間を記録する。

### フェーズ 5: CI(依存: フェーズ 1。フェーズ 3・4 と並行してよい)

- **変更するもの**: `ci.yml`・`ci_changes.py`・`ci_result.py`・`test_ci_*.py`
- **追加するテスト**:
  - `test_ci_changes.py`: 新しい規則それぞれ(`apps/web/tests/real-backend/x.spec.ts` が web と admin_real_backend だけで e2e にならない、`tests/integration/admin-real-backend/compose.test.yaml`、新スクリプト、`apps/*`・`deploy/compose`・`scripts/lib`・`infra/opensearch` に admin_real_backend が付く)。`FormatOutputsTest` の全キー、`RUN_ALL` に含まれること。
  - `test_ci_result.py`: 必要なのに skipped なら失敗、不要で skipped なら成功、failure・cancelled なら失敗、出力キーがなければ入力不正。
  - `test_ci_workflow.py`: `needs` と `EXPECTED_JOBS` の一致に加え、新ジョブの `if:` が `needs.changes.outputs.admin_real_backend` を参照すること、スクリプトを実行すること、アップロードが `failure() || cancelled()` であること。
- **検証**: `python3 -m unittest discover -s .github/scripts`。`ci_changes.decide_from_paths` を代表的なパスで呼んで選択を確認する。

### フェーズ 6: 文書(依存: フェーズ 4・5)

- `apps/web/README.md` の新しい節: 目的、前提(Docker・Node・`npx playwright install chromium`)、実行コマンド(全体・`--keep`・絞り込み)、結合テストとの排他、固定ポートと使用中のときの対処(他のコンテナは止めない)、環境変数、`--keep` のスタックに直接 Playwright を実行する手順、出力先と trace の見方、所要時間の目安、注入しない方針と対象外、スキップを作る仕組み(G1 の結果を反映)
- ルート README の CI の各表と `.claude/rules/e2e-testing.md` を更新する。
- **検証**: `apps/web` で `npm run format:check`。リンクと表の整合を目で確かめる。

### フェーズ 7: 全体の検証(メインエージェント)

- `apps/web` で `npm run lint`・`format:check`・`build`・`test`
- `python3 -m unittest discover -s .github/scripts`
- `scripts/run-admin-real-backend-test.sh` を 1 回実行し 8 件が成功
- 既存の維持: `scripts/run-api-integration-test.sh` を 1 回実行して成功(スモークとは排他なので順番に。約 9 分)。モック E2E は `--list` の件数がフェーズ 0 と同じこと、`tests/e2e/admin/smoke/` と `tests/e2e/infrastructure/` を実行。全件は CI で確かめる。
- `git status` で `data/`・`results/`・`test-results/` が追跡対象に出ないこと

## レビューフェーズ

- **担当**: `code-reviewer` と `test-reviewer` を並列で実行する。
- **`web-ui-reviewer` は省略する**: プロダクトの画面・コンポーネント・スタイルを変えないため。テストは実画面をブラウザで操作し、それ自体が検証になる。
- **対象**: フェーズ 0 の SHA からの差分すべて。新規・変更ファイルの一覧を依頼文に明記する。
- **渡す文脈**: `0000`・`0001`・本プラン・各フェーズの作業記録。
- **`code-reviewer` の観点**: スクリプトの後始末の安全性(利用者のデータを消さない・ロック・`rm -rf` の対象)、誤接続の防止、`ci_changes.py` の規則の順序と漏れ・`ci-result` の配線、公開範囲(publish は 127.0.0.1 だけ)、README の正確さ
- **`test-reviewer` の観点**: 期待値が独立に組み立てられているか、待ち方の安定性(固定の sleep がない・上限がある)、テストの独立性とリトライ時の一意性、8 件が要件を満たしているか、変異を入れたときに失敗するか
- **依頼時の注意**:
  - 結合テストとスモークは同じロック・ポートを使うので同時に実行できない。ポート 9200 は別プロジェクトの Fess が使っていることがある。使用中なら止めずに報告してもらう。
  - **`test-reviewer` の変異確認中は、結合テスト・スモーク・E2E を実行しない**(メインエージェントも実行しない)。
  - スモークの実行結果は、フェーズ 7 の記録を渡す。

### レビュー指摘への対応

- Critical / Important は `code-implementer` が修正し、指摘したレビュアーが再レビューする。
- Suggestion / Nitpick は対応するかを判断し、理由とともに作業記録に残す。
- すべて「指摘なし」か Critical / Important が解消済みになるまで、レビューフェーズを完了としない。修正後はフェーズ 7 の該当する検証をやり直す。

## PR と CI のフェーズ(メインエージェント)

- コミットして push し、PR を作る(マージはユーザーが行う)。
- `.github/**` を変えるので全件実行になる。`ci-result` が成功すること、新ジョブ `admin-real-backend` が success であること、スキップの検証が Linux で実際に行われたこと、flaky の件数を確認する。
- 失敗したときは成果物 `admin-real-backend-logs` で原因を調べる。Linux でスキップを作れなかったときはゲート G1 に戻る。
- 結果(run の ID・所要時間・flaky)を作業記録に残す。

## タスクレビューフェーズ

- **実施する**: 実装フェーズが複数あり、CI の品質ゲートも変えるため。
- **順序**: レビューフェーズと PR・CI の確認が終わり、作業記録を作ったあとに `task-reviewer` を実行する。
- **観点**: 要件・プラン・作業記録・実際の変更・CI の結果の突き合わせ。G1 の判断の記録。完了条件 5 項目。
- Critical / Important は該当工程に差し戻して修正し、再度 `task-reviewer` でレビューする。

## テスト方針

| 対象 | 方法 |
| --- | --- |
| スモーク 8 件 | ローカルではスクリプトで実行(リトライなし。連続 3 回)。CI では新ジョブで実行(リトライ 2) |
| CI の判定 | `test_ci_*.py`(unittest)と、PR での全件実行 |
| 既存の維持 | api の結合テストを 1 回ローカルで実行。モック E2E は件数の比較と一部の範囲をローカルで実行し、全件は CI で確かめる |
| フロントの品質 | `lint`・`format:check`・`build`・`test` |

## リスクと対策

| リスク | 対策 |
| --- | --- |
| macOS で権限 000 によるスキップを作れない | フェーズ 2 で先に確かめる。ゲート G1 でユーザーが判断する |
| CI(Linux)でもスキップを作れない | PR で確定する。G1 に戻る。CI では必須にして黙って飛ばさない |
| 不安定(起動直後の「異常」、クロールの待ち、自動更新の間隔) | 固定の sleep を使わない。上限つきの `expect` / `expect.poll` で待つ。ダッシュボードは「更新」を押して待つ。CI はリトライ 2。ローカルでは連続 3 回で確認 |
| 「新規」の判定のずれ | `existence` は索引にあるかで決まる。`locked.md` は一度も登録されないので「新規」 |
| クロールの待ち時間が長い | 専用の上書き設定でポーリング間隔を短くする(実測で確定)。共有の `crawledSource` でクロールを 1 回にまとめる(全体で 2 回) |
| ポートの衝突(Fess の 9200 など) | 事前確認で中止し使用元を表示する。他のコンテナは止めない。文書に対処を書く |
| 結合テストとの同時実行 | 共通のロックで拒否する。レビュー中・変異確認中の実行を調整する |
| 開発用のスタック(8090)を書き換えてしまう | 環境変数のガードで止める。スクリプトは事前に 8090 が空いていることを確認する |
| CI の時間が増える | 新ジョブは別のランナーで並列に動く。`apps/web/tests/real-backend/**` だけの変更ではモック E2E の 4 シャードを動かさない |
| 新ジョブが継続的に不安定 | 運用ルールは未決。ルート README の「緊急時の無効化」に沿って戻せる |

**ロールバック**: 追加したファイルを削除し、`ci.yml`・`ci_*.py`・テスト・README の変更を戻す(PR の revert)。プロダクトのコードと既存のテスト基盤は変えないので、影響は CI とテストに限られる。

## 未解決事項

- macOS(と CI の Linux)で権限 000 によるスキップを作れるか。フェーズ 2 と PR で確定し、作れなければゲート G1 でユーザーが判断する。
- 新 CI ジョブが不安定なときの運用ルール(定期実行だけに切り替えるか)。必要になったときにユーザーが判断する。
- 要件定義の「1 MiB 超の 413」は実装と食い違う。本文の上限は対象外なので今回は影響しない。
- it-common のログ名と文言に「pytest」が残る(許容。改善するなら別の作業)。
