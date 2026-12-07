# 0005 コード・テストのレビューと対応(フェーズ 4)

## 実施した作業

- code-reviewer と test-reviewer に並列でレビューを依頼した(対象: `apps/web/eslint.config.js`・`apps/web/tests/support/dependencyRules.test.ts`・`apps/web/tests/support/shared/unmockedApi.test.ts`・`apps/web/README.md`。比較基準 `491f02e`)。
- どちらも Critical・Important はなし。Suggestion・Nitpick のうち、テストの境界の取りこぼし 4 件をメインエージェントが直接対応した(テストに行を足すだけの軽微な修正のため)。

## code-reviewer の結果

- 判定「可」。tests の規則の引き継ぎ(`buildTestRules()` の展開)、`files` の重なりなし、設計書 v0.8 との一致、README の正確さを確認。`npx eslint .` 成功、`dependencyRules.test.ts` 234 件成功。
- [Nitpick] 静的 import の (a)(b)(`no-restricted-imports` の `regex`)は大文字小文字を区別せず、(d)(f)(esquery)は区別する(`../Admin/x` の動的 import は止まらない)。
  - **対応しない**。実在するディレクトリは小文字の `admin` だけで実害がなく、既存パターンにそろえて `caseSensitive` を付けない判断(0004)に反しないため。

## test-reviewer の結果

- テストの信頼度「十分」。要件カバレッジはすべて ○。変異確認 19 種中 15 種を検出、4 種が生存。作業ツリーが元に戻っていることを `cmp` で確認済み。
- 指摘と対応:
  - [Suggestion] S-3 入れ子のパスで shared のファイルがどのゾーンにも属さなくなる変化(新ゾーンの `files` を直下だけにする変異 M11)を検出できない → **対応**。`EXPECTED_ZONE` に `tests/support/shared/sub/sample.ts` → `tests-support-shared` を追加
  - [Suggestion] S-1 (a)(b) の正規表現の先頭側の境界(M08)が未検証 → **対応**。許される行に `importing('./sysadmin/x')` を追加
  - [Suggestion] S-2 (d)(f) の `@/admin` 単体の分岐(M09)が未検証 → **対応**。違反行に `import('@/admin')`(動的)と `typeof import('@/admin')`(型の位置)を追加
  - [Nitpick] N-1 テンプレートリテラルの途中に `/api/admin/v1` が現れる行がない(M13) → **対応**。違反行に `` `http://localhost:15173/api/admin/v1/${1}` `` を追加
  - [Nitpick] N-2 `describe('依存ルール(R1〜R17)の違反サンプル')` の名前が新しい規則を含まない → **対応しない**。テストの見出しは `tests/support/shared: …` と出て実害が小さく、既存の名前を残すことを優先した

## 変更したファイル

- `apps/web/tests/support/dependencyRules.test.ts`(違反 3 行・許される 1 行・`EXPECTED_ZONE` 1 行を追加。234 → 239 件)

## 検証(`apps/web` で実行)

- `npx vitest run tests/support/dependencyRules.test.ts`: 239 件成功
- `npm run lint`: 成功。`npx prettier --check tests/support/dependencyRules.test.ts`: 成功
- 生存していた変異の再確認(`eslint.config.js` を scratchpad に退避し、1 つずつ変えて実行。終了後 `cmp` で一致を確認し、退避ファイルを削除):
  - M08 先頭の境界を外す → 1 件失敗(検出)
  - M09 `@/admin` 単体の分岐を外す → 2 件失敗(検出)
  - M11 新ゾーンの `files` を直下だけにする → 1 件失敗(検出)
  - M13 shared の TemplateElement を先頭一致にする → 1 件失敗(検出)。最初に足した `` `${location.origin}/api/admin/v1/jobs` `` は 2 つ目の要素が `/api/...` で始まるため検出できなかったので、`http://localhost:15173/api/admin/v1/${1}` の形に直した
- E2E は実行していない(Vitest のファイルだけの変更。理由は 0004 と同じ)

## 未対応事項・次にやること

- 修正は Suggestion・Nitpick への対応のみのため、再レビューは省略した(プラン 0002 の 6 章: 再レビューは Critical / Important の修正時)。変異確認で効果を確かめた。
- フェーズ 5: task-reviewer でタスク全体をレビューする。
