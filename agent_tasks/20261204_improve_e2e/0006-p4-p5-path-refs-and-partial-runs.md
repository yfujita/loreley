# 0006 P4・P5: パス参照の追従と、部分実行・件数比較の確認

日付: 2026-12-04
担当: メイン

## P4: パス参照の追従(コメントのみ)

- src の9ファイルのコメント(`CrawlStartDialog.test.ts:2,35`・`JobCancelDialog.test.ts:2`・`JobRerunDialog.test.ts:2`・`LockReleaseDialog.test.ts:2`・`SourceDeleteDialog.test.ts:111`・`DocumentsTable.test.ts:2`・`DocumentsPage.test.ts:3`・`JobsTable.test.ts:2`・`JobsListPage.test.ts:3`)の `tests/e2e/{jobs,sources,documents}.spec.ts` を、`tests/e2e/admin/{jobs,sources,documents}/` に直した。
- `tests/support/admin/screenCases.ts:1` の `tests/e2e/crossCutting.spec.ts` を `tests/e2e/admin/cross-cutting/` に直した。
- `tests/e2e/admin/shell/shell.spec.ts:301` の `sources.spec.ts`(分割で消えたファイル名)を `admin/sources/sourcesResponsive.spec.ts` に直した。該当テスト(「S1・S2・ダイアログでページ全体の横スクロールがない」)が `sourcesResponsive.spec.ts` にあることを `--list` で確認済み。
- 残りの言及の確認: `setupVuetify.ts:12` は P1 で `tests/support/admin/mount.ts` に更新済み。`resizeObserverStub.ts:5`・`opensearchRequest.spec.ts:3` の `opensearch.spec.ts` は、ファイルが存在する(`admin/opensearch/`)ため変更不要。`tests/support/setup.ts` は移動していないため、`client.test.ts`・`vite.config.ts` の言及は変更不要。`dependencyRules.test.ts` の `tests/support/sample.ts` は実在しない仮想パス。
- `README.md:64-65` の旧 spec パスは P6 で直す(未対応)。
- 旧 spec のファイル名(`jobs|sources|documents.spec`)の言及は、`tests`・`src`・`playwright.config.ts` に残っていない(grep で0件)。

## P5: 部分実行と件数比較(全件実行は P7b で行うため、ここでは実施しない)

### 件数の最終比較(P4 の後)

- E2E: 729 tests in 35 files。正規化済み一覧は P0 と `diff` が空、`sha256` 同一。
- Vitest: 190 files / 3151 tests passed。typecheck・lint・format:check: 成功。

### 選択の確認(`--list`)

| 指定 | 件数 | 期待 |
| --- | --- | --- |
| (全件) | 729 / 35 files | 729 |
| `tests/e2e/admin/` | 715 / 33 files | 729 − infrastructure 14 = 715 |
| `tests/e2e/infrastructure/` | 14 / 2 files | smoke 5 + mockApi 9 |
| `tests/e2e/admin/jobs/` | 139 / 9 files | 139 |
| `tests/e2e/admin/sources/` | 116 / 9 files | 88 + sourceForm 28 |
| `tests/e2e/admin/documents/` | 76 / 8 files | 60 + documentsFetching 16 |
| `tests/e2e/admin/jobs/ tests/e2e/admin/sources/` | 255 / 18 files | 139 + 116 |
| `tests/e2e/admin/documents/ -g "読み取り専用"` | 3 | describe の3件 |
| `tests/e2e/admin/documents/ -g "更新ボタンは手動のみ"` | 1 | 1件 |
| `…/documentsReadOnly.spec.ts:30` | 1 | 1件 |
| `…/sources/sourceDetailLock.spec.ts` | 12 | 12 |

### 部分実行の動作確認(1本ずつ順番に実行)

| # | コマンド | 結果 |
| --- | --- | --- |
| 1 | `tests/e2e/infrastructure/` | 14 passed(21.7s) |
| 2 | `tests/e2e/admin/jobs/` | 139 passed(4.4m。分割した spec を含む機能ディレクトリ) |
| 3 | `tests/e2e/admin/sources/sourceDetailLock.spec.ts` | 12 passed(40.5s。spec 単位) |
| 4 | `tests/e2e/admin/documents/ -g "読み取り専用"` | 3 passed(24.2s。describe 単位) |
| 5 | `tests/e2e/admin/documents/documentsReadOnly.spec.ts:30` | 1 passed(19.0s。**個別テスト1件**。`file:line`) |

- 4 の初回は、メインのシェル(zsh)で `$args` が単語分割されず、引数が1つの文字列になって実行エラーになった。コマンドの誤りであり、テストの失敗ではない。引数を分けて再実行し、成功した。
- 実行前にポート 15173 が空いていることを `lsof` で確認し、終了後に playwright・vite のプロセスが残っていないことを `ps` で確認した。
- `admin/` 全体の実行は、プランどおり P7b の全件に含める。

## 変更したファイル(P4)

- `apps/web/src/admin/**/*.test.ts` の9ファイル(コメントのみ)、`apps/web/tests/support/admin/screenCases.ts`(コメントのみ)、`apps/web/tests/e2e/admin/shell/shell.spec.ts`(コメントのみ)

## 未対応事項・次のアクション

1. P6: README・`.claude/rules/e2e-testing.md`・設計書 v0.5 を document-writer に依頼する(`README.md:64-65` の旧パスを含む)
2. P7: code-reviewer・test-reviewer(並列)、document-reviewer(P6 後)。比較基準は BASE `d2681dca964a06f8c2833eb319388694b62a0ef1`
3. P7b: 指摘対応後に全件を1回実行する
4. P8: task-reviewer
