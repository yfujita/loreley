# 0012 レビュー指摘の修正

## 実施した作業の概要

0011 で「対応する」とした指摘を code-implementer が修正した(2026-12-08)。Chromium の事前確認(対応しない)は変えていない。

## 変更したファイル

- `apps/web/tests/real-backend/admin/crawl.spec.ts`: J2 の状態を見出し内の状態タグ(`.status-tag`)に絞り、開いた時点は `/^(実行待ち|実行中|成功)$/`、終端は `toHaveText('成功')` の完全一致。S2 の直近ジョブのカードと見出しも `.status-tag` の完全一致。開いた時点の状態を `test.info().annotations` に記録。テスト名から「自動更新で」を外した(冒頭のコメントに、自動更新を通ったかは保証しないと明記)
- `apps/web/tests/real-backend/admin/documents.spec.ts`: `x1-state-error` がないことの確認(4 か所)を行の件数・空状態の確認の後に移動。スキップ行の試行回数と抽出失敗行のサイズを独立した定数から作る
- `apps/web/tests/real-backend/support/seedDocuments.ts`: `EXTRACT_FAILED_CONTENT`、`CRAWLED_SOURCE_EXPECTED.extractFailedSizeBytes`(`Buffer.byteLength` で 22)・`skippedAttempts`(1)
- `apps/web/tests/real-backend/admin/apiErrors.spec.ts`: 400 の後の 404 が補助的な確認である旨のコメント
- `.github/scripts/test_ci_workflow.py`: `test_uploaded_reports_are_where_playwright_writes_them`(`playwright.config.ts` の `outputDir`・`outputFolder` をリポジトリのルートからのパスに直し、ci.yml のアップロード path に含まれることを確かめる)
- `README.md`: 成果物を展開した後の HTML レポートを `apps/web/playwright-report/real-backend/`、trace を `apps/web/test-results/real-backend/` に修正(理由も添えた)
- `apps/web/README.md`: モック E2E を実行すると `test-results/real-backend/` の trace も消える旨を 1 文

## 検証

- 実装担当: `apps/web` の lint・format:check・build 成功、`python3 -m unittest discover -s .github/scripts` 166 件成功、`scripts/run-admin-real-backend-test.sh` で 8 件成功(flaky なし)、loreley-it のコンテナ・プロセスの残りなし。
- メインエージェントの再確認: unittest 166 件 OK、lint・format:check 成功、crawl.spec.ts の「成功」の確認が `.status-tag` の完全一致になっていること。

## 判断・設計上の理由

- 状態タグは `StatusTag.vue` の `v-chip.status-tag`。既存のモック E2E(`opensearch.spec.ts:143`)も `.status-tag` を完全一致で確かめている。
- annotations の値は参考情報(自動更新を通ったかの目安)なので、確認直後に読む間の状態変化は許容。

## 未対応事項・次にやること

- test-reviewer の再確認(M2 の変異を crawl.spec.ts が検出すること、戻した後に 8 件成功)。
- CI の成果物の中の実際の階層は PR の CI で確かめる。
