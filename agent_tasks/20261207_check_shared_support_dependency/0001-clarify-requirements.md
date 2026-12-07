# 0001 要件確認

## 実施した作業

- requirements-clarifier で要件定義(0000)の不明点・矛盾・不足を洗い出した。
- ユーザーに 2 点(Q1・Q2)を確認し、回答を得て要件を確定した(STATUS: REQUIREMENTS_READY)。
- 作業ブランチ `task/check-shared-support-dependency` を作成した。

## ユーザー回答(2026-12-07)

- **Q1 設計書の改訂**: module-structure を v0.8 として差分改訂する。`system-designer` が起草し、`document-reviewer` がレビューする。対象範囲に `docs/v0.x/system-design/ui-admin/frontend/` の module-structure を加える。
  - 理由: v0.7 の 6 章(`ui-admin-frontend-module-structure-v0.7.md:792`)は「`apps/web/tests/**`・`*.test.ts` に適用するのは R2 と R3 の一部だけ。他の規則は対象外」と明記しており、新しい検査と食い違う。
- **Q2 `unmockedApi.test.ts` のサンプル URL**: 該当する行ごとに `// eslint-disable-next-line no-restricted-syntax -- 理由` を付ける。

## 対象範囲(確定)

- `apps/web/eslint.config.js`
- `apps/web/tests/support/`(`dependencyRules.test.ts`、`shared/unmockedApi.test.ts` への無効化コメントの追加)
- `apps/web/README.md`
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.8.md`(新規。v0.7 からの差分改訂。Q1 で追加)

## スコープ外

- 将来のアプリ用のディレクトリや設定の作成
- `shared/` の汎用化(`e2eServer.ts` の base URL の分離など)
- `shared/` に、R1 に相当するその他の禁止(`vue-router`・`@tanstack/vue-query` など)を足すこと(`queryTesting.ts` が `@tanstack/vue-query` を使うため)
- `tests/support/` の直下と `admin/` の検査の変更
- `dependencyMatrix.test.ts` の変更(`src/` の行列のため)
- `.claude/rules/e2e-testing.md` の更新(正本の README を参照する構成のため)

## 確定した要件

### 1. 検査手段

- 既存の ESLint の仕組みで検査する。別のテストで文字列を照合する方式はとらない。
  - `/api/admin/v1` の文字列は、R3 ですでに `no-restricted-syntax` の `Literal`・`TemplateElement` セレクタで検査している(`eslint.config.js:278-285`)。import ではない文字列も同じ方式で検査できる。
  - 回帰テストは `dependencyRules.test.ts` に行を足して書く。
- `eslint.config.js` に `tests/support/shared/**` 専用のゾーンを新設する。
  - 既存の `loreley/zone/tests`(`TEST_FILES = ['**/*.test.ts', 'tests/**/*.ts']`)では shared と admin を区別できない。
  - flat config では同じ規則を設定するブロックが複数あると後のブロックが前を置き換える(`eslint.config.js:6-9`)。そのため新ゾーンは既存の tests ゾーンの規則をすべて引き継ぐ(R2: `@/admin/api/**` と相対パスによる深い import の禁止・動的 import の R2、R3 の一部: `fetch`・`XMLHttpRequest`・`@hey-api/*`)。
  - そのうえで次を禁止する。
    - `tests/support/admin/` への相対 import
    - `@/admin` と `@/admin/**` の import(型だけの import も含む)
    - `src/admin/` を指す相対 import(`../../../src/admin/...` など)
    - 上の 3 つを指す動的 `import()`
    - 文字列 `/api/admin/v1`(リテラルとテンプレートリテラル)
  - `files` が重ならないよう、既存の tests ゾーンの `ignores` に shared を足す。ゾーンの印(`loreley-zone:<名前>`)も付ける。

### 2. 回帰テスト(`dependencyRules.test.ts`)

- 違反になるべき行(`tests/support/shared/` のファイルに書いた場合): `tests/support/admin/` への相対 import、`@/admin/**` の import(値と型)、`src/admin/` への相対 import、文字列 `/api/admin/v1`(リテラルとテンプレートリテラル)、admin への動的 `import()`
- 許される行: `e2eServer.ts` と同じ形の `/admin/` を含む URL、`shared/` の中どうしの相対 import、`tests/support/admin/` から `shared/` への import、既存の tests ゾーンで許されている書き方を shared で書いた場合
- `EXPECTED_ZONE` に、`tests/support/shared/` のファイルが新ゾーンだけに属する行を足す。
- 既存の行は消さない。

### 3. 許容する例外

- `e2eServer.ts:6` の `E2E_BASE_URL`(`` `http://${E2E_HOST}/admin/` ``): どの検査パターンにもかからない。設定・無効化コメントでの例外は不要で、「許される」行で明示する。
- `unmockedApi.test.ts` の 7〜8 行目(`/api/admin/v1/...` のサンプル): 文字列の検査にかかる。各行に理由つきの `eslint-disable-next-line no-restricted-syntax` を付ける(Q2)。同じファイルの 16〜20 行目と `unmockedApi.ts:5`(コメント)は検査にかからない。
- 現状の `shared/` の import 先は `@playwright/test`・`vitest`・`@tanstack/vue-query`・`./unmockedApi` だけで、ほかに手を入れる箇所はない。

### 4. README(`apps/web/README.md`)

- 検査の内容(対象・禁止事項・ESLint のゾーンと回帰テストという仕組み)と、許容する例外を書く。
- 書く場所は「依存ルール」(135 行付近)か `tests/support/` の振り分けの説明(88〜94 行)。91 行目の例外の記述に `unmockedApi.test.ts` のサンプルを足す。

### 5. 設計書(module-structure v0.8)

- v0.7 を基にした差分改訂。`system-designer` が起草し、`document-reviewer` がレビューする。
- 改訂する節の候補: 6 章の注記(792 行)、7.1 の補足(858 行)、2.4 の `eslint.config.js` の行(822 行の方針)。確定は `system-designer` に任せる。
- R1〜R17 の番号と内容は変えない。新しい規則を R 番号にするか注記にするかは `system-designer` が判断し、「案」として返されたらユーザーに確認する。
- 実装は設計書の改訂とレビューが済んでから進める。

### 6. 検証

- `apps/web` で `npm run lint` と `npm run test` を実行する。
- E2E は不要(変更は ESLint 設定・Vitest・README・文書だけで、E2E の実行内容に影響しない。根拠は `.claude/rules/e2e-testing.md`)。
- PR の `ci-result` が成功することを確認する(`apps/web/.*` の変更で Web の検査が選ばれる。`.github/scripts/ci_changes.py:124`)。

## 完了条件

- [ ] `shared/` に admin への依存(`tests/support/admin/` と `src/admin/` への相対 import、`@/admin/**`、`/api/admin/v1` の文字列、admin への動的 import)を追加すると、lint とテストが失敗する。
- [ ] 現在の `shared/` が検査を通る。例外は `unmockedApi.test.ts` の理由つきの無効化コメントと、`e2eServer.ts` の「許される」行として明示されている。
- [ ] `dependencyRules.test.ts` に違反の行・許される行・ゾーンの所属の行が追加され、既存の行を消していない。
- [ ] 検査の内容と例外が `apps/web/README.md` に書かれている。
- [ ] module-structure v0.8 が作られ、`document-reviewer` のレビューを経ている。6 章・7.1 と実装が食い違っていない。
- [ ] `npm run lint` と `npm run test` が成功する。

## 制約・前提

- 既存のテストケースを消さない。プロダクトの機能は変えない。
- `shared/` の定義は v0.7 の 7.1(858 行)に従う(要件定義が参照する v0.5 と内容は同じ。最新版は v0.7)。
- `vi.mock('<パス>')` のように文字列の引数でモジュールを指す書き方は検査の対象外(`/api/admin/v1` を含む場合は文字列の検査にかかる)。

## 未解決事項・次にやること

- 設計書 v0.8 の具体的な改訂範囲と、新しい規則の扱い(R 番号か注記か)は `system-designer` に任せる。「案」が返った場合だけユーザーに確認する。
- 次は planner でプランを作成し、ユーザーの承認を得る。プランには、設計書の起草とレビューを実装より前の工程として入れる。
