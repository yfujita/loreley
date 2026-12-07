# 0006 タスクレビューと対応(フェーズ 5)

## 実施した作業

- task-reviewer でタスク全体をレビューした。Critical・Important はなし。Suggestion 2 件・Nitpick 2 件(すべて記録の正確さに関するもの)。
- 指摘に対応し、コミット直前の全件の検証を行った。

## 指摘と対応

- [Suggestion] 0001/0002 の完了条件「lint とテストが失敗する」と実際の動きがずれている → **解釈を明記する**。
  - 完了条件の解釈: 実ファイルの `shared/` に admin への依存を足すと **lint**(`npm run lint`)が失敗する。検査そのものが弱まると **回帰テスト**(`dependencyRules.test.ts`)が失敗する(0004・0005 の変異確認)。要件 0000 の「lint **または** テストが失敗する」を満たす。
- [Suggestion] 設計書 v0.8 に「未実装」の記述と、1 行ずれた行番号が残っている → **直した**(事実の修正で設計判断は変わらないため、メインエージェントが直接修正した)。
  - 冒頭の版記述: 「本版の作成時点では検査は未実装」→ 実装済み(0004・0005)と記載
  - 改訂履歴の「実装との関係」: 実装済みであることと、版参照を v0.8 に直したことを記載
  - 6 章の注記の行参照: `eslint.config.js:278-285` → `:279-286`、`:327` → `:328`(`TESTS_SUPPORT_SHARED_DIR` の 1 行追加でずれた分)
- [Nitpick] document-reviewer の Suggestion・Nitpick の対応が指摘ごとに追えない → **対応表を下に記載**。
- [Nitpick] 0005 の対応後に全件のテストと typecheck を実行した記録がない → **下の検証結果に記載**。

### フェーズ 2(document-reviewer)の指摘と対応の対応表

初回レビュー:

| 指摘 | 対応 |
| --- | --- |
| [Important] 型の位置の `import()` が検査をすり抜ける | ユーザー回答で「検査で止める」→ (f) として追加。`import.meta.glob` は止めず「検査の限界」に記載(メイン判断) |
| [Suggestion] 引き継ぎの行に `@hey-api/*`・`XMLHttpRequest` がない | 対応。引き継ぎの行を R2・R3 の 4 種にし、R 番号を含むメッセージで判定 |
| [Suggestion] shared で R2 のメッセージが二重になり誤誘導する | ユーザー回答で「二重を許し、新規則のメッセージで補う」 |
| [Suggestion] (d) の判定式が書かれていない | 対応。判定式の例を追加 |
| [Suggestion] 版の参照の追従先の列挙が不足 | 対応。README:175 を追加。E・A の版参照は変えないと明記 |
| [Nitpick] プラン承認の出典 | 対応(再レビューでさらに修正) |
| [Nitpick] 7.1 の木の `shared/` の行に v0.8 の注記がない | 対応 |

再レビュー:

| 指摘 | 対応 |
| --- | --- |
| [Important] (f) の判定式の例が typescript-eslint 8.74.0 で効かない | 対応。`TSImportType[source.value=...]` に差し替え |
| [Suggestion] 0003 の出典が別タスクを指す | 対応。「Issue #62 のタスクの 0003」に修正 |
| [Nitpick] ユーザー回答とメイン判断の帰属の混在 | 対応。書き分けた |

## 変更したファイル

- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.8.md`(実装状況の記述と行参照の修正)

## 検証(コミット直前。`apps/web` で実行)

- `npm run lint`: 成功(exit 0)
- `npm run typecheck`: 成功(exit 0)
- `npm run format:check`: 成功
- `npm run test`: 190 ファイル・3193 件成功(0004 の 3188 件 + 0005 で追加した 5 件)
- E2E は実行していない(理由は 0004 と同じ。全件は PR の CI で実行される)

## 未対応事項・次にやること

- フェーズ 6: コミット・PR 作成・`ci-result` の確認。
