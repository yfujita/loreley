# 0006 フェーズ 5: CI

## 実施した作業の概要

code-implementer がフェーズ 5(CI への新ジョブ `admin-real-backend` の追加)を実装・検証した(2026-12-08)。フェーズ 3・4 と並行して実施した(触るファイルは重ならない)。Docker・結合テスト・スモーク・E2E は実行していないので、新ジョブが実際に動くかは PR の CI で確かめる。

## 変更したファイル

- `.github/workflows/ci.yml`
  - `changes` の outputs に `admin_real_backend`
  - 新ジョブ `admin-real-backend`(`it` の後ろ。`needs: changes`、`if: needs.changes.outputs.admin_real_backend == 'true'`、`timeout-minutes: 45`、matrix なし)。checkout → sysctl → setup-node → `apps/web` で npm ci → Playwright の版の取得・キャッシュ・install / install-deps(e2e と同じ。キャッシュキーも共有)→ `set -o pipefail` でスクリプトを `tee admin-real-backend.log`
  - 成果物 `admin-real-backend-logs`: `if: always()`、`admin-real-backend.log`・`apps/web/test-results/real-backend/`・`apps/web/playwright-report/real-backend/`・`tests/integration/admin-real-backend/results/`、`if-no-files-found: warn`、保存 14 日、`overwrite: true`
  - `ci-result` の `needs` に追加
- `.github/scripts/ci_changes.py`: `Selection.admin_real_backend`・`union`・`RUN_ALL`・`format_outputs`・`RULES`(プランの表のとおり。`apps/web/tests/real-backend/.*` は `apps/web/.*\.md` の後、`apps/web/.*` の前)。`_ALL_IT` を `_ALL_STACK_TESTS`(全 IT + admin_real_backend)に置き換え(使用箇所は deploy/compose と scripts/lib の 2 か所)
- `.github/scripts/ci_result.py`: `EXPECTED_JOBS` に `admin-real-backend`、`required_jobs` に `admin_real_backend`
- `.github/scripts/test_ci_changes.py`・`test_ci_result.py`・`test_ci_workflow.py`: 新しい規則・境界(`real-backendx`・`admin-real-backendx` など)・和集合・出力キー・必須の判定・入力不正・ジョブの配線(`if`・pipefail と tee・`always()` のアップロードと 4 パス)のテスト

## 検証

- `python3 -m unittest discover -s .github/scripts`: 165 件成功(変更前 156 件)。メインエージェントが再実行して 165 件 OK を確認。
- 変異確認(実装担当がスクラッチのコピーで実施): needs から外す・アップロード条件を戻す・pipefail を消す・if を誤る・path を消す・`required_jobs` から外す・real-backend の規則を消す・`_ALL_STACK_TESTS` から外す、の 8 種類をすべてテストが検出。
- `decide_from_paths` の選択(false と `[]` は省略):

| パス | 選択 |
| --- | --- |
| `apps/web/tests/real-backend/admin/x.spec.ts` | web, admin_real_backend |
| `apps/web/src/x.ts` | web, openapi, e2e, it=[api], admin_real_backend |
| `apps/web/README.md` | web |
| `tests/integration/admin-real-backend/compose.test.yaml` | admin_real_backend |
| `scripts/run-admin-real-backend-test.sh` | admin_real_backend |
| `tests/integration/api/x.py` | it=[api] |
| `deploy/compose/compose.yaml` | it=[indexer,crawler,api], admin_real_backend |
| `scripts/lib/it-common.sh` | it=[indexer,crawler,api], admin_real_backend |
| `apps/crawler/src/x.py` | python=[crawler], it=[crawler,api], admin_real_backend |

## 判断・設計上の理由

- アップロード条件は 0003 S-1 の `always()`(0002 のフェーズ 5 の「failure() || cancelled() であること」は 0003 で置き換え済み)。
- `working-directory: apps/web` は Playwright 関連のステップに個別に付けた(スクリプトはリポジトリのルートから実行するため、ジョブ全体の `defaults` にしない)。
- G1 は不要と確定したので、`LORELEY_REAL_BACKEND_REQUIRE_SKIP` のような環境変数は追加しない。
- `retries: 2` は `process.env.CI` が前提。GitHub Actions が `CI=true` を自動で付ける。

## 未対応事項・次にやること

- フェーズ 6 でルート README の「CI」の表に反映する(依存関係の表の新しい 3 行と既存行への追加、ジョブの表、成果物の表「3 種類」→「4 種類」、ローカルでの再現の表)。
- 成果物の path と `playwright.config.ts` の出力先は手で揃えている(それを確かめるテストはない)。出力先を変えるときは ci.yml も変える。
- 既存コードの ruff 指摘(test_ci_changes.py の PIE807)は今回の変更と無関係のため対応しない。
- PR の CI で、新ジョブの success・成果物の常時アップロード・Linux でのスキップ・flaky 件数・`ci-result` を確かめる。
