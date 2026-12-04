# 0007 P6・P7: 文書の作成と、code / test / document のレビュー

日付: 2026-12-04
担当: document-writer(P6)、code-reviewer・test-reviewer・document-reviewer(P7)、メイン(指摘の精査・対応・検証)

## P6: 文書(document-writer)

- `apps/web/README.md`(正本): 品質ゲートの最後を「変更範囲に応じた E2E」に変更。「テスト」の Playwright の構成・絞り込みの例を新パスで記載。support(`admin/`・`shared/`・直下)の役割と振り分け基準。ディレクトリ構成。「E2E の実行範囲」節(原則3つ、変更箇所 → 実行範囲の表)を新設。
- `.claude/rules/e2e-testing.md`(新規。`paths: apps/web/**`): README を正本とする要点と手順。
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md`(新規): v0.4 を複製して差分改訂(冒頭の版記述・改訂履歴、2.1・7.1・7.2・7.3、8.3 FMOD-P-19 の追記)。v0.4 は未変更。新しい FMOD-P の ID は作っていない。

## P7: レビューの結果と対応

### code-reviewer(Critical 0・Important 0・Suggestion 1・Nitpick 2)

総評「可」。BASE との差分は、移動・import のパス・コメント・ヘッダー・Helpers への切り出し(`satisfies` 化と prettier の折り返しを含む)に収まっている。R100 以外のファイルを全件読み、元ファイルと分割後ファイルの行の多重集合を比較した(差は `satisfies` 化7箇所と折り返しのみ)。誤接続防止(`LORELEY_DEV_API_TARGET`・`reuseExistingServer: false`・ガードの経路)は維持。`satisfies` 化は妥当(型は弱まらない)。

| 指摘 | 対応 |
| --- | --- |
| Suggestion: jobs の分割で、元ヘッダーの「AF-4・5・7・8・9・10 を実ブラウザで確かめる」が消えた | **対応済み**。`jobsHelpers.ts` のヘッダーに「jobs/ の spec 全体で AF-4・5・7・8・9・10 を実ブラウザで確かめる(再編前の jobs.spec.ts のヘッダーから引き継ぐ)」を追加(コメントのみ)。各 AF を担当するファイルへの振り分けは、元ヘッダーに対応づけがなく推測になるため行わない |
| Nitpick: `admin/smoke/smoke.spec.ts` のヘッダーが `shell.spec.ts` とファイル名だけ | **対応済み**。`admin/shell/shell.spec.ts` に変更 |
| Nitpick: import 順が整っていない | 対応しない(0005 のとおりスコープ外) |

### test-reviewer(Critical 0・Important 0・Suggestion 2・Nitpick 1)

総評「十分」。E2E 729件の一覧は基準と `diff` が空(sha256 一致)。BASE の worktree との比較で、`tests/e2e` 全体のトップレベル文(コメント・import を除く)の多重集合が、`export` と `satisfies` 化を除いて完全に一致(186種)。skip/only/fixme/slow の追加なし。独立性・`fullyParallel` 維持。`shared/` は BASE と R100。変異確認2件:
- `shared/e2eTest.ts` の `guard.assertNone()` をコメントアウト → 「assertNone の配線」の `test.fail` が `Expected to fail, but passed.` で落ちた
- `documentsReadOnly.spec.ts:30` の期待値を変更 → 落ちた
- 2件とも元に戻した。メインが再確認した(`e2eTest.ts:14` に `guard.assertNone()` が有効な状態、`documentsReadOnly.spec.ts` の `toBe(before)`、worktree 削除済み、プロセス残りなし、15173 空き)

| 指摘 | 対応 |
| --- | --- |
| Suggestion: `shared/` の独立性を機械的に検出する規則がない | **対応しない**(要件にない機能の追加になるためスコープ外)。申し送り |
| Suggestion: `infrastructure/` が admin の support に依存していることを文書に明記する | **対応済み**。README・rules・v0.5 の7.1に明記 |
| Nitpick: `snackbar`・`dialog` の重複 | 対応しない(BASE からの重複。P-4 のとおり統合しない) |

### document-reviewer(Critical 0・Important 3・Suggestion 4・Nitpick 4)

実体との一致(件数・パス・コマンド・`src/admin` の実ディレクトリ・v0.4 との差分が配置の節に限られること)は確認済み。

| 指摘 | 対応 |
| --- | --- |
| Important: features 行に `admin/cross-cutting/` がない | **対応**(画面の見た目・構造・ダイアログを変える場合は cross-cutting も実行) |
| Important: 「迷ったら全件」と「共通基盤以外は勝手に全件を実行しない」の矛盾(0002 の表から引き継いだ誤り) | **対応**。「迷ったら 1 段広い範囲(機能 → `admin/`)。`admin/` でも足りないと思うときは、全件を実行せず、ユーザーに確認する」に統一。0002 は書き換えず、本記録で訂正する(0002 5.1 の「迷ったら」行は本記録が優先) |
| Important: v0.5 の「確定/案」の区分が改訂履歴と FMOD-P-19 の行で食い違う | **対応**。確定は support の admin/shared の振り分け(0001 Q1)のみ。直下に残すもの・配置・分割はプランの案で実装済み。「マージ前の全件は CI の責務」は、ユーザー回答が「任せようと思っている」という意向だったため「方針(ユーザー意向)」に弱めた |
| Suggestion: FMOD-P-19 の太字記法 | 対応 |
| Suggestion: 「迷ったら admin/ に置く」(承認のない決定) | 3か所から削除 |
| Suggestion: rules の表の抜粋の注記 | 対応 |
| Suggestion: 表の優先関係・「全件」の行が広すぎる・`screenCases.ts` の行 | 対応(shared 行を E2E で使う5ファイルに絞る、Vitest 専用ファイルを E2E 不要の行へ、`*.test.ts` だけは優先して E2E 不要、`screenCases.ts` は `admin/cross-cutting/`) |
| Suggestion: api 行の生成物の列挙 | 対応(`generated/`・`responseShapes.ts`・`index.ts`・`openapi/` を含め `admin/` 全体と明記) |
| Nitpick: `:LINE`、「J2」の説明、件数の時点 | 対応 |
| Nitpick: README:131 の v0.2 参照 | 対応しない(範囲外。申し送り) |

メインの検証: v0.4 は未変更、旧文言(「迷ったら admin/ に置く」)は3文書で0件、`:<行番号>` 表記、FMOD-P-19 の太字の対、prettier 成功を確認した。修正後の再レビューは document-reviewer に依頼した(結果は次の作業記録に記載)。

## 申し送り(追加)

- 設計書 v0.4 を参照する他文書(`api/api-base-design-v0.2・v0.3`、`api/admin/admin-api-module-structure-v0.2`、`api/admin/admin-api-architecture-v0.3`、`ui-admin/frontend/ui-admin-frontend-architecture-v0.4`)の v0.5 への参照更新の要否は、ユーザー判断(旧版文書は変更しない慣例のため、今回は更新しない)。
- `shared/` が `admin/` に依存しないことを機械的に検出する規則(ESLint・`dependencyRules.test.ts` など)は未整備。必要なら別タスクで検討する。
- v0.5 の本文に残る v0.4 の記述(FMOD-U-8 の候補名 `tests/e2e/smoke.spec.ts`、2.1・7.1 の `baseURL` の 5173)は、改訂履歴に「変えていないもの」と明記済み。
- README:131 の v0.2 参照が古い(範囲外)。

## 変更したファイル

- 上記の文書3ファイル(新規2・更新1)、`apps/web/tests/e2e/admin/jobs/jobsHelpers.ts`・`apps/web/tests/e2e/admin/smoke/smoke.spec.ts`(コメントのみ)

## 未対応事項・次のアクション

1. document-reviewer の再レビュー結果の確認と、指摘があれば対応
2. P7b: 全件 `npm run test:e2e` を1回実行(失敗時は 0003 の判定基準)。直前に typecheck・lint・format:check・Vitest を再実行する
3. P8: task-reviewer
