# 0005 P2〜P4 ワークフロー・E2E 設定の実装

作成日: 2026-12-04

## 実施した作業の概要

プランの P2(ワークフローの骨格と単体系ジョブ)、P3(E2E)、P4(IT)を、同じ `ci.yml` を段階的に編集する内容で、`ci-result` の `needs` に 8 ジョブが必要なため、**1 回の依頼にまとめて**code-implementer に実装させた(プランからの小さな変更。作業記録は 1 本にまとめた)。メインエージェントが検証を再実行した。

## 変更したファイル

新規:
- `.github/workflows/ci.yml`: 9 ジョブ(changes / ci-scripts / python / web / openapi / e2e / e2e-report / it / ci-result)
- `.github/scripts/ci_e2e_report.py`、`test_ci_e2e_report.py`(14 件): e2e-report の集計と、blob の欠損検知(YAML 内のシェルから切り出した)

変更:
- `apps/web/playwright.config.ts`: `retries: process.env.CI ? 2 : 0`、`reporter: process.env.CI ? [['blob'], ['list']] : 'list'`。trace・`forbidOnly` は変更なし
- `apps/web/.gitignore`: `blob-report/` を追加(依頼にない追加。`CI=1` のローカル実行で blob が未追跡になるのを防ぐ)

変更していない: `scripts/run-*-integration-test.sh`、`scripts/lib/`、各アプリのテスト本体、pyproject、ロックファイル。

## 固定した Action(すべてコミット SHA。メインエージェントが `gh api` で実在を確認)

| Action | 版 | SHA |
| --- | --- | --- |
| actions/checkout | v7.0.1 | 3d3c42e5aac5ba805825da76410c181273ba90b1 |
| astral-sh/setup-uv | v10.4.2 | 36300bab3f61b84e19f32b6bd26b7897f3c7e951 |
| actions/setup-node | v7.2.0 | 8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce |
| actions/upload-artifact | v7.0.2 | cf430e030ddbb5b0abf93d22962f4752f3646cd9 |
| actions/download-artifact | v8.0.2 | 9000827ccba6bdab643e8b6fd33ac0654aef8333 |
| actions/cache | v6.1.0 | 55cc8345863c7cc4c66a329aec7e433d2d1c52a9 |

## 検証

- actionlint 1.7.12(Docker): `.github/workflows/ci.yml` に指摘なし(メインエージェントも再実行して exit 0 を確認)
- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s .github/scripts`: 95 件成功(P1 の 81 件 + 14 件。メインエージェントも再実行)
- P3(a): `CI` なしで `tests/e2e/infrastructure/` と `tests/e2e/admin/smoke/` を実行し、15 件成功(31.5 秒)。`blob-report` は作られない
- P3(b): `CI=1` で `--shard=1/2`(8 件)・`--shard=2/2`(7 件)を、`PLAYWRIGHT_BLOB_OUTPUT_DIR` を変えて順に実行。blob が出力され、`merge-reports --reporter=html,json` で HTML と JSON ができた(expected 15、unexpected 0、flaky 0)。欠損検知: 期待シャード 2 では exit 0、期待シャード 3 では exit 1 で、取得分の集計は残る
- flaky の動作: 一時的な flaky spec(`testInfo.retry === 0` で失敗。実行後に削除済み)を `CI=1` で実行し、`retries: 2` が効いて「1 flaky」になった。JSON の `stats.flaky=1` を読め、HTML の `data/` に Trace の zip が入る
- `playwright.config.ts` の prettier・eslint・`vue-tsc -p tsconfig.node.json`、`npm run gen:api:check`: 成功
- 実行後に vite・playwright・docker run のプロセスが残っていないことを確認(実装者・メインエージェント)。IT はローカルで実行していない

## 判断・設計上の理由

- **IT の診断情報(C7)**: スクリプトを変えずに実現できた。`it-common.sh` の `on_exit` が、終了コードが 0 以外のとき `down -v` の前に `print_diagnostics`(`compose ps -a` と `compose logs --tail 100`)を標準出力に出す。これが `2>&1 | tee` で `it-<x>.log` に入る。限界: timeout で強制終了されたとき、診断出力がログに入らないことがある。
- 全アップロードに `overwrite: true` を付けた(失敗したジョブだけを再実行したとき、同名 artifact の衝突で失敗しないため)。
- 全 checkout に `persist-credentials: false` を付けた。
- シャード数 4 は `--shard=…/4` と e2e-report の `E2E_EXPECTED_SHARDS` の 2 か所にある(strategy の値は env から参照できないため)。コメントで注意書きを入れた。
- `ci_e2e_report.py` は、unexpected(テストの失敗)だけでは e2e-report を失敗にしない(失敗は `e2e` ジョブの結果として `ci-result` に伝わる)。`ci_result.py` は `flaky_count` を表示するだけで、成否には使わない(P1 の仕様のまま)。
- 成果物の名前: `blob-report-shard-<i>`、`playwright-report`、`it-<c>-logs`(保存期間 14 日)。

## 未対応事項(P7 の実 Runner で確認する)

- 4 シャードで `actions/cache` が同じキーを同時に保存する競合(warning で済む想定)
- ブラウザのキャッシュありの経路(`install-deps`)
- `it` の OS 依存を含むイメージビルドの時間
- Python 3.12 での `ci-scripts`(手元は 3.13.4)
- 全件の E2E と IT は未実行(P7 の PR 上の CI で確認)

## 次にやること

- P5: `code-reviewer`・`test-reviewer` を並列で依頼する。対象は `.github/workflows/ci.yml`、`.github/scripts/*`、`apps/web/playwright.config.ts`、`apps/web/.gitignore`、`.gitignore`。比較基準は `ca30f2c9fdf9048d1f868708b73eed7ee56cfa5b`。`test-reviewer` の変異確認中は E2E・IT を実行しない。
