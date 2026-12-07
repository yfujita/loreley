# 0002 作業プラン

planner が作成した。ユーザーの承認待ち。

## 1. 目的と完了条件

`apps/web/tests/support/shared/` が admin 固有のものに依存していないことを、ESLint の検査と回帰テストで機械的に確かめられるようにする。根拠は 0001 の確定要件。

完了条件(0001 の完了条件と同じ):
- [ ] `shared/` に次のどれかを足すと、`npm run lint` と `npm run test` が失敗する。
  - `tests/support/admin/` への相対 import
  - `src/admin/` への相対 import
  - `@/admin/**` の import(値・型)
  - 文字列 `/api/admin/v1`(リテラル・テンプレートリテラル)
  - admin への動的 `import()`
- [ ] 今の `shared/` が検査を通る。例外は次の 2 つで、どちらも明示されている。
  - `unmockedApi.test.ts`: 理由つきの無効化コメント
  - `e2eServer.ts`: 回帰テストの「許される」行
- [ ] `dependencyRules.test.ts` に、違反の行・許される行・ゾーン所属の行が足されている。既存の行は消していない。
- [ ] `apps/web/README.md` に、検査の内容と例外が書かれている。
- [ ] module-structure v0.8 が作られ、`document-reviewer` のレビューを通っている。6 章・7.1 と実装が食い違っていない。
- [ ] `npm run lint` と `npm run test` が成功する。PR の `ci-result` も成功する。

## 2. 確定事項と前提

確定事項(0001 から):
- Q1: 設計書は module-structure v0.8 として差分改訂する。`system-designer` が起草し、`document-reviewer` がレビューする。
- Q2: `unmockedApi.test.ts` 7〜8 行目のサンプル URL には、行ごとに `// eslint-disable-next-line no-restricted-syntax -- 理由` を付ける。
- 検査は ESLint の新しいゾーン(`tests/support/shared/**` 専用)で行う。
  - 新ゾーンは、既存の tests ゾーンの規則をすべて引き継いだうえで、禁止を足す。flat config では、同じ規則を持つブロックが複数あると後のものが前のものを置き換えるため(`apps/web/eslint.config.js:6-9`)。
  - 既存の tests ゾーンの `ignores` に shared を足し、`files` が重ならないようにする。
  - 新ゾーンにも印 `loreley-zone:<名前>` を付ける。
- スコープ外: 0001 の「スコープ外」のとおり。

前提(慣習的なデフォルトとして置いたもの):
- ゾーン名は `tests-support-shared` などにし、`shared-` で始めない。`RULE_BY_ZONE`(`eslint.config.js:352-366`)の `shared-` 接頭辞と混同しないため。最終的な名前は実装担当が決める。
- 新ゾーンの規則は、`buildTestRules()`(`eslint.config.js:298-345`)の設定に禁止パターンを足す形で組み立てる。同じ規則のオプションは、1 つのブロックにまとめて書く。
- `eslint.config.js:3` のコメントにある設計書の参照(v0.7)を v0.8 に更新する。
- 外部の仕様を調べる必要はない(ESLint flat config の振る舞いは、リポジトリ内のコメントと既存の実装で確認できる)。そのため調査フェーズは置かない。
- E2E は実行しない。変更が ESLint 設定・Vitest のファイル・README・文書だけで、E2E の動きに影響しないため。根拠は `.claude/rules/e2e-testing.md` の「Vitest だけの変更 → E2E 不要」。全件は PR の CI が実行する。

## 3. 影響範囲

| ファイル | 変更内容 |
| --- | --- |
| `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.8.md` | 新規。v0.7 からの差分改訂 |
| `apps/web/eslint.config.js` | 新ゾーンの追加(573-580 行付近)、tests ゾーンの `ignores`、3 行目の版番号 |
| `apps/web/tests/support/dependencyRules.test.ts` | 違反サンプル(893 行付近)、許される行(915 行付近)、`EXPECTED_ZONE`(933 行付近)に行を足す |
| `apps/web/tests/support/shared/unmockedApi.test.ts` | 7〜8 行目に無効化コメントを付ける |
| `apps/web/README.md` | 88〜94 行(特に 91 行目の例外)と、「依存ルール」(135 行付近)のどちらか、または両方 |

v0.7 で改訂の候補になる箇所(最終判断は `system-designer`):
- 6 章の注記(792 行付近)
- 2.4 の `eslint.config.js` の行(822 行の方針)
- 7.1 の補足(858 行付近)

## 4. 調査フェーズ

置かない。理由は 2 章の前提を参照。

## 5. 実装フェーズ

### フェーズ 1: 設計書 v0.8 の起草(担当: `system-designer`)

- 入力: 0000、0001、このプラン、v0.7 の設計書、`apps/web/eslint.config.js`、`apps/web/tests/support/` の構成
- 作業: v0.7 を基に v0.8 を作る。
  - 冒頭に改訂履歴(v0.7 からの変更点)を足す。
  - 6 章・7.1・2.4 などのうち、必要な節を改訂する。
  - R1〜R17 の番号と内容は変えない。
  - 新しい規則を R 番号にするか注記にするかは `system-designer` が判断する。
- 成果物: v0.8 の文書と、「案」として扱う判断の一覧。
- 完了条件: 0001 の確定要件 1 と 3 が、設計書に過不足なく書かれている。
- 禁止事項: `agent_tasks` の作業記録・`STATUS.md`、コードには書き込まない。

### フェーズ 2: 設計書のレビュー(担当: `document-reviewer`)とユーザー確認

- 対象: v0.8。比較の基準は v0.7。参照文書は 0000・0001・このプラン。
- 指摘への対応:
  - Critical / Important: `system-designer` が直して、再レビューする。
  - Suggestion / Nitpick: 対応するかどうかを判断し、作業記録に残す。
- ゲート: `system-designer` やレビューから「案」が返ったら、メインエージェントがユーザーに確認する。
  - 回答は「確定済みの回答」として添えて `system-designer` を再呼び出しし、設計書に反映する。
  - 未承認の案が残っている間は、フェーズ 3 に進まない。
- 完了条件: レビューが「指摘なし」か、Critical / Important がすべて解消している。案はすべて承認済み。
- 作業記録: 1 と 2 をまとめて、1 件残す。

### フェーズ 3: 実装(担当: `code-implementer`)

開始時点のコミット SHA を作業記録に書き、レビューの比較基準にする。

1. **`eslint.config.js`**
   - `tests/support/shared/**` 専用のゾーンを足す。
   - tests ゾーンの規則をすべて引き継ぎ、次を禁止する。
     - `tests/support/admin/` への相対 import
     - `@/admin`・`@/admin/**`(型だけの import も含む)
     - `src/admin/` への相対 import
     - 上の 3 つへの動的 `import()`
     - `/api/admin/v1`(`Literal`・`TemplateElement`)
   - tests ゾーンの `ignores` に shared を足す。
   - 3 行目の版番号を v0.8 にする。
2. **`dependencyRules.test.ts`**
   - 0001 の確定要件 2 の違反の行と許される行を足す。
   - 許される行には、`e2eServer.ts` と同じ形の `/admin/` を含む URL を明示する。
   - `EXPECTED_ZONE` に、`tests/support/shared/` のファイルが新ゾーンだけに属することを確かめる行を足す。
   - 既存の行は消さない。
3. **`unmockedApi.test.ts`**: 7〜8 行目に、理由つきの `eslint-disable-next-line no-restricted-syntax` を付ける。
4. **`README.md`**
   - 検査の対象・禁止事項・仕組み(ESLint のゾーンと回帰テスト)を書く。
   - 例外(`e2eServer.ts` と `unmockedApi.test.ts`)を書く。
   - 91 行目の例外の記述に、`unmockedApi.test.ts` を足す。
5. **検証**(`apps/web` で実行)
   - `npm run lint` と `npm run test` が成功する。
   - 一時的な違反ファイルで、lint が失敗することを確かめる。
     - `tests/support/shared/` に、違反の種類ごとのファイルを一時的に置く。対象は相対 import(admin・src/admin)、`@/admin`(値・型)、`/api/admin/v1`、動的 import の各種類。
     - `npx eslint <file>` が失敗することを確かめる。
     - 確かめたら、`/bin/rm -f` で消す。
   - 回帰テストが本当に検出することを確かめる。新ゾーンを一時的に外すと `dependencyRules.test.ts` が失敗することを確かめ、そのあと元に戻す。
   - 最後に `git status` を見て、一時ファイルが残っていないことを確かめる。
6. 作業記録には、実行したコマンドと結果を書く。E2E を実行しなかった理由も書く。

依存関係: フェーズ 3 は、フェーズ 2 のゲートを通ってから始める。

## 6. レビューフェーズ(フェーズ 4)

- 担当: `code-reviewer` と `test-reviewer`。互いに独立しているので、並列で実行する。
- 対象ファイル: `apps/web/eslint.config.js`、`apps/web/tests/support/dependencyRules.test.ts`、`apps/web/tests/support/shared/unmockedApi.test.ts`、`apps/web/README.md`
- 比較基準: フェーズ 3 の開始時点のコミット SHA
- 渡す文脈: 0000、0001、このプラン、フェーズ 3 の作業記録、v0.8 の設計書
- 観点:
  - `code-reviewer`: 既存の tests ゾーンの規則が欠けずに引き継がれているか。ゾーンの `files` が重なっていないか。
  - `test-reviewer`: 違反と許可の境界が網羅されているか。変異確認では、検査を外すとテストが失敗するか。
  - 変異確認の間は、結合テストと E2E を回さない。
- 省略するレビュー:
  - `web-ui-reviewer`: 画面・コンポーネント・スタイルを変えないため。
  - `document-reviewer`(README について): README の追記は実装の説明で、`code-reviewer` の対象に含める。設計書はフェーズ 2 でレビュー済み。
- 指摘への対応:
  - Critical / Important: `code-implementer` が直す。`npm run lint` と `npm run test` をもう一度実行し、同じレビュアーに再レビューを頼む。
  - Suggestion / Nitpick: 対応するかどうかを判断し、作業記録に残す。
- 完了条件: 両方のレビューが「指摘なし」か、Critical / Important がすべて解消している。

## 7. タスクレビューフェーズ(フェーズ 5)

- 含める理由: 実装フェーズが複数ある(設計書と実装)。
- 担当: `task-reviewer`
- 順序: フェーズ 4 が完了し、その作業記録ができてから実行する。
- 渡す文脈: タスク名(`agent_tasks/20261207_check_shared_support_dependency/` の配下すべて)
- 観点: 要件・プラン・作業記録・実際の変更が一致しているか。特に、v0.8 の 6 章・7.1 と実装が一致しているか。コードとテストの単体の品質はフェーズ 4 で見たので、重ねて見ない。
- 指摘への対応:
  - Critical / Important: 該当する工程に差し戻して直し、もう一度 `task-reviewer` でレビューする。
  - Suggestion / Nitpick: 対応するかどうかを判断し、作業記録に残す。
- 完了条件: 「指摘なし」か、Critical / Important がすべて解消している。

## 8. PR と CI(フェーズ 6)

- 変更をコミットし、`task/check-shared-support-dependency` から PR を作る。
- `ci-result` が成功することを確かめる。`apps/web/.*` の変更があるので、Web の検査が選ばれる(`.github/scripts/ci_changes.py:124`)。
- 失敗したら、`README.md` の「CI」に従ってログを調べ、直す。
- マージはユーザーが行う。

## 9. テスト方針

- 静的検査: `npm run lint`。今の `shared/` が通ることを確かめる。
- 回帰テスト: `npm run test`。`dependencyRules.test.ts` で、違反・許可・ゾーン所属を確かめる。
- 検出できることの確認: 一時的な違反ファイルと、新ゾーンを外す変異(フェーズ 3 の手順 5)。
- E2E: ローカルでは実行しない(理由は 2 章)。全件は PR の CI が実行する。

## 10. リスクと対策

- **リスク**: 新ゾーンが tests ゾーンの規則を引き継ぎ忘れ、shared の R2・R3 の検査が抜ける。
  - **対策**: 「既存の tests ゾーンで許される書き方・禁止される書き方を shared で書いた場合」の行を、回帰テストに足す。`code-reviewer` も観点として確かめる。
- **リスク**: `files` が重なり、規則が置き換わる。
  - **対策**: `EXPECTED_ZONE` で、shared のファイルが新ゾーンだけに属することを確かめる。
- **リスク**: 文字列の検査が、正当な `/admin/` の URL まで止めてしまう。
  - **対策**: `e2eServer.ts` と同じ形の URL を、許される行で確かめる。
- **リスク**: 一時ファイルや変異が残る。
  - **対策**: 検証の最後に `git status` で確かめる。
- **ロールバック**: 変更は設定・テスト・文書だけなので、PR を revert すれば戻せる。

## 11. 未解決事項

- v0.8 で、新しい規則を R 番号にするか注記にするか。フェーズ 1 で `system-designer` が判断し、「案」として返ったらフェーズ 2 でユーザーに確認する。
