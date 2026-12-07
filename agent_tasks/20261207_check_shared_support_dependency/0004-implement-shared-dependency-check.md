# 0004 実装と検証(フェーズ 3)

## 比較基準

- フェーズ 3 開始時点のコミット: `491f02e`(設計書 v0.8 と作業記録 0001〜0003 をコミットした時点)

## 実施した作業

code-implementer が、設計書 v0.8 の 6 章の注記「`tests/support/shared/` の依存の制限」どおりに実装した。設計書との食い違いはない。

## 変更したファイル

- `apps/web/eslint.config.js`
  - 3 行目の設計書参照を v0.8 に。
  - 定数 `TESTS_SUPPORT_SHARED_DIR` と関数 `buildTestsSupportSharedRules()` を新設。`buildTestRules()` の結果を展開し、`no-restricted-imports` の patterns に (a)(b)(c)、`no-restricted-syntax` に (d)(e)(f) を足して 1 ブロックにまとめる(tests の規則を書き写さないので、将来の変更に自動で追従する)。
  - `loreley/zone/tests` に `ignores: ['tests/support/shared/**']` を追加。
  - ブロック `loreley/zone/tests-support-shared`(`files: ['tests/support/shared/**/*.ts']`、印 `loreley-zone:tests-support-shared`)を追加。
- `apps/web/tests/support/dependencyRules.test.ts`
  - shared の節に、違反 19 行・引き継ぎ 6 行・許される 9 行を追加。`EXPECTED_ZONE` に 3 行(`setup.ts` → `tests`、`shared/e2eTest.ts`・`shared/unmockedApi.test.ts` → `tests-support-shared`)を追加。既存の行は消していない。
  - 新規則の違反行は `依存ルール(tests/support/shared)`、引き継ぎの行は `依存ルール(R2)`・`依存ルール(R3)` を含むメッセージで判定する。
- `apps/web/tests/support/shared/unmockedApi.test.ts`: サンプル URL の 2 行に `// eslint-disable-next-line no-restricted-syntax -- URL の判定に使うサンプルで、Admin API への依存ではない` を追加。
- `apps/web/README.md`: `shared/` の説明(91 行目)に例外と lint の検査を追記。「依存ルール」に小見出し「`tests/support/shared/` の依存の制限」を新設(禁止事項・仕組み・例外・検査の限界)。137 行・175 行の設計書の版参照を v0.8 に。

## 判断・設計上の理由(設計書の範囲内で細部を決めた点)

- (a)(b) は `^\.{1,2}/(?:.*/)?admin(?:/|$)`。既存パターンにそろえて `caseSensitive` は付けない。
- (c) は `withChildren('@/admin')`。`allowTypeImports` は付けない。
- (d)(f) の正規表現は変数 `adminSpecifierRegex` で共有し、セレクタは設計書の例と同じ。
- 回帰テストに設計書の列挙を具体化した境界の行を足した(違反: `export … from`、shared 内の `./admin/x`、`tests/e2e/admin/`、shared の `*.test.ts`、モックのパス。許される: `./adminLikeName`、shared 内への動的 import、外部パッケージ、`tests/support/admin/` が公開口の型とモックのパスを使う行)。

## 検証結果(`apps/web` で実行)

code-implementer の実行結果:
- `npm run lint`・`npm run typecheck`・`npm run format:check`: 成功
- `npm run test`: 3188 件成功(`dependencyRules.test.ts` は 234 件)
- `npx eslint --report-unused-disable-directives-severity error tests/support/ eslint.config.js`: 成功(無効化コメントは 2 つとも使われている)
- 一時的な違反ファイル 9 種(相対 admin・相対 src/admin・値・型・`.test.ts`・動的 import・リテラル・テンプレート・型の位置の import)を `tests/support/shared/` に置くと、`npx eslint` が 9 ファイルとも失敗。確認後に削除
- 変異確認(`dependencyRules.test.ts`): 新ゾーンを外す → 27 件失敗、`TSImportType` のセレクタを無効化 → 2 件失敗、引き継ぎの import パターンを外す → 3 件失敗、引き継ぎの構文規則を外す → 1 件失敗、globals を外す → 2 件失敗、tests ゾーンの `ignores` を外す → 2 件失敗。元に戻したことを `cmp` で確認

メインエージェントの再確認:
- `npm run lint`: 成功。`npm run test`: 190 ファイル・3188 件成功
- 違反を含む内容を stdin で `tests/support/shared/zz.ts` として lint し、相対 import・`/api/admin/v1`・型の位置の `import()` の 3 件が shared の規則のメッセージで報告されることを確認
- `git status`: 変更は上の 4 ファイルだけ。一時ファイルは残っていない

E2E は実行していない。変更は ESLint 設定・Vitest のファイル・README だけで、`.claude/rules/e2e-testing.md` の「Vitest だけの変更 → E2E 不要」に当たる。全件は PR の CI で実行される。

## 未対応事項・次にやること

- 0003 の未解決事項「(f) の `TSImportType` セレクタが実際に報告するか」は、変異確認と stdin での lint で解消した。
- フェーズ 4: code-reviewer と test-reviewer で並列レビュー(対象は上の 4 ファイル、比較基準 `491f02e`)。
