# 20261214_add_shared_test_dependency_rule

(ユーザの依頼により agent がおおまかに記載した下書き。2026-12-14。着手前に内容を確認・修正する)

## 背景・目的

`apps/web` の依存ルール R1(`shared/` は `admin/`・`search/` を import しない)は、`src/shared` の実装には掛かるが、テストには掛かっていない。Search View が加わって `shared` を 2 つのアプリで使うようになったので、テストにも R1 を掛けて、`shared` が片方のアプリに依存しない状態を lint で守る。

## 要件

### 現状(As-Is)

- `src/shared/**/*.test.ts` は、汎用のテストのゾーン(`eslint.config.js` の `loreley/zone/tests`)に入っていて、`admin/`・`search/` 側への import が止まらない
- `src/shared` のテスト 9 件が Admin のテスト補助に依存している
  - `src/shared/ui` の 8 件: `tests/support/admin/mount.ts` の `mountInLayout`
  - `src/shared/api/fetchWithTimeout.test.ts`: `tests/support/admin/fetchStub.ts` の `useFetchStub`
- `mount.ts` は `@/admin/app/setupVuetify` を import し、`fetchStub.ts` は Admin の `apiErrors` の型を使う
- これらの補助は Admin のテストから広く使われている(`mount` は約 70 ファイル、`fetchStub` は約 35 ファイル)
- Search 側にも同じ役割の補助(`tests/support/search/mount.ts`・`fetchStub.ts`)がある

### あるべき姿(To-Be)

- `src/shared` のテストが、`admin/`・`search/` の実装とテスト補助に依存していない
- 依存すると `npm run lint` が失敗する

### 具体的にやること

- `src/shared` のテストが使う補助を、アプリに依存しない形で `tests/support/shared/` に置く(Admin の補助を移すか、`shared` 向けに小さく切り出すかはプランで決める)
- `eslint.config.js` に `src/shared` のテストのゾーン(`tests-src-shared`)を足す
- `tests/support/dependencyRules.test.ts` に、拒否と許可のサンプルを足す
- `apps/web/README.md` の「依存ルール」を更新する(設計書の更新が要るかも確認する)

## 対象範囲

- `apps/web/src/shared/**/*.test.ts`
- `apps/web/tests/support/`(`shared/`・`admin/`)
- `apps/web/eslint.config.js`
- `apps/web/README.md`

## スコープ外

- 製品コードの変更
- Admin と Search のテスト補助を全面的に統合すること
- テストの内容(検証していること)の変更

## 制約・前提条件

- 依存を追加しない
- 既存のテストの件数と検証内容を減らさない
- Admin のテストの import の書き換えは、必要な範囲に抑える

## 完了条件

- [ ] `src/shared` のテストに、`admin/`・`search/` とそのテスト補助への import がない
- [ ] `src/shared` のテストから `admin/`・`search/` 側を import すると、`npm run lint` が失敗する(サンプルのテストがある)
- [ ] `typecheck`・`lint`・`format:check`・`npm test` が成功する
- [ ] PR の CI(`ci-result`)が成功する

## 成果物

- 上の「具体的にやること」の変更

## 補足・参考情報

- 経緯: `agent_tasks/20261208_implement_search_view_2_ui/` の 0000(申し送り)と 0001(Q1: 別タスクに切り出す)
- 最初の指摘: `agent_tasks/20261208_implement_search_view_1_foundation/0011-phase8-docs-follow-up.md`
- 設計: `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` の 13 章(差分版 v0.2 の 11 章)
