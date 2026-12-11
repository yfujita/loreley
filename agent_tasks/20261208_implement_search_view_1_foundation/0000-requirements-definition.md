# 20261208_implement_search_view_1_foundation

> 要件定義の下書き(メインエージェントが設計書から作成。2026-12-08)。着手前にユーザーが確認・修正する。
>
> 2026-12-11 更新(ユーザーの指示でメインエージェントが反映): タスク `20261209_improve_search_view_design` で Search View の設計が v0.2 に改訂された(UI・機能設計・フロントエンド設計。差分版で、v0.1 → v0.2 の順に読む)。本タスクに関わる追加は、フロントエンド設計 v0.2 16 章の ST-5・ST-6 の追加と、SFE-U-11・13。

## 順番(前タスク・後続タスク)

Search View の実装は次の 4 タスクで、この順に進める。

| # | タスク | 前タスク(着手条件) |
| --- | --- | --- |
| **1** | **`20261208_implement_search_view_1_foundation`(本タスク。土台)** | `20261208_create_search_view_design`(PR #107。マージ済み) |
| 2 | `20261208_implement_search_view_2_ui`(画面の実装) | 1 のマージ |
| 3 | `20261208_implement_search_view_3_nginx_log_query`(Issue #99。アクセスログの検索語の対策) | なし(1・2 と並行できる)。4 より前に終える |
| 4 | `20261208_implement_search_view_4_delivery`(配信) | 2 と 3 のマージ |

- **前タスク**: `20261208_create_search_view_design`(完了。PR #107 でマージ済み)。本タスクの設計はすべてそこで確定している。
- **後続タスク**: 2(画面の実装)は本タスクのマージ後に着手する。

## 背景・目的

Search View の設計(機能設計・UI デザイン・フロントエンド設計)が完了した。設計書は、Search View の実装の前に `apps/web` の土台を整える前提タスク ST-3〜ST-8 を定めている(フロントエンド設計書 16 章。A v0.9 の HO-96)。本タスクで土台を作り、画面の実装(タスク 2)を始められる状態にする。

## 要件

### 現状(As-Is)

- `apps/web` は Admin View だけをビルド・配信している。Search のビルド設定・型生成・依存規則・E2E のプロジェクトはない。
- HTTP の汎用処理は `src/admin/api` にあり、Search から使えない(依存規則 SR-1)。

### あるべき姿(To-Be)

- 空の Search の画面が `npm run dev:search` で開く。
- Search のビルド・lint・型生成の検査・E2E(中身が空の Search のプロジェクト)が通る。
- Admin View の振る舞いは変わらない。配信(Nginx・Dockerfile)はまだ変えない。

### 具体的にやること

フロントエンド設計書 16 章の ST-3〜ST-8(詳細は各節。v0.1 と v0.2 の 16 章を重ねて読む):

- ST-3: `vite.search.config.ts` の新設、`package.json` のスクリプト(`dev:search`・`build` など)、`tsconfig.node.json`・`.gitignore`・`.prettierignore`(SFE 3.2・3.6)
- ST-4: Search API の型生成(`openapi-ts.config.ts` の配列化、`scripts/gen-api.sh`・`gen-api-check.sh`、生成物のコミット、`openapi_export.py` の docstring(HO-98)、ルート README の「CI」)(SFE 5.2。HO-91 の (2)(3))
- ST-5: `shared/` の見直し(HTTP の汎用処理を `shared/api` へ移す、`statusMaps.ts` に `document`、`icons.ts` に `mdiChevronUp`・`mdiMagnify`)(SFE 12 章)
  - v0.2 の追加: `shared/ui/StateBlock.vue` に名前付きのスロット `illustration` を足す(既定の中身は今のアイコン。Admin の見た目・振る舞いは変えず、Admin のテストが通ること)(SFE v0.2 12.4。SFE-P-33)
- ST-6: ESLint のゾーンと依存規則のテスト(SR-1〜10、R3・R13 の文言)(SFE 13 章)
  - v0.2 の追加: `search/components/` から `@/search/assets/*.jpg`(キャラクターの画像)を import できること(ゾーンの規則で拒否されないか。SFE v0.2 11 章・SFE-U-13)
- ST-7: Playwright の 2 つ目のプロジェクトと開発サーバー、`globalSetup.ts`、Vitest の setup、`.claude/rules/e2e-testing.md`・README の E2E の範囲の表(SFE 9 章。RF-12)
  - v0.2 の追加: v0.2 では h1 を視覚的に隠す。`globalSetup` が待つ `h1` を Playwright が「表示されている」と見なすかを試し、見なさなければ待つ要素をキーワードの入力欄にする(SFE-U-11)
- ST-8: CI(`ci.yml`・`ci_changes.py`)の確認。変更は要らない見込み。E2E のシャードの所要時間を確かめる
- 実機での確認(HO-101 の (1)(2)(3)(5)): 開発サーバー・ビルドの動作と Admin への副作用、生成物の実物、E2E・ビルドの所要時間
- 設計書の追従(v0.2 の追加): Admin のフロントエンドのモジュール構成(`ui-admin-frontend-module-structure-v0.9.md` 3.2 の `shared/ui` の表)に、`StateBlock` の `illustration` スロットを書き足す(SFE v0.2 17 章の RF-19)

## 対象範囲

- `apps/web/`(設定・`src/shared/`(`shared/ui/StateBlock.vue` のスロットの追加を含む)・`src/admin/api` の移動・`src/search/` の最小の入口・テストの土台)
- `apps/api/src/loreley_api/search/openapi_export.py`(docstring だけ)
- `.claude/rules/e2e-testing.md`・ルート `README.md`
- `docs/v0.x/system-design/ui-admin/frontend/`(RF-19 の追従)
- 必要に応じて `.github/`(ST-8)

## スコープ外

- Search View の画面の実装(タスク 2)
- Nginx・Dockerfile・`/` の行き先の変更(タスク 4)
- アクセスログの対策(タスク 3)
- Admin View の機能・デザインの変更

## 制約・前提条件

- フロントエンド設計書(`ui-search-frontend-v0.1.md` と差分版 `ui-search-frontend-v0.2.md`)・Admin のフロントエンド設計(E v0.7・F v0.9)の確定事項に従う。
- Admin の公開口と振る舞いを変えない(ST-5 の移動は内部だけ)。Admin の既存テストがそのまま通ること。
- 設計(VG3-3)は土台を「Search View の実装タスクの最初のフェーズ」としていたが、ユーザー判断(2026-12-08)で独立したタスクにした。必要なら HO-96・SFE 16 章の記述を合わせる。

## 完了条件

- [ ] `npm run dev:search` で空の Search の画面が開く
- [ ] ビルド・lint・型チェック・型生成の検査・Vitest・E2E(Admin と空の Search)が通る
- [ ] Admin View の振る舞いが変わっていない(既存のテストが通る)
- [ ] HO-96・HO-98 の状態、HO-101 の該当項目の確認結果が記録されている
- [ ] レビュー(code-reviewer・test-reviewer など)の指摘が解消されている
- [ ] PR の `ci-result` が成功している

## 成果物

- `apps/web` の設定・スクリプト・`src/shared`・`src/search` の入口・テストの土台
- 型生成の生成物(Search)
- 規約・README の更新

## 補足・参考情報

- フロントエンド設計書: `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md`(3・5・9・12・13・16 章、20.4 の SFE-U)と、差分版 `ui-search-frontend-v0.2.md`(11・12.4・16 章、20.4 の SFE-U-11・13。17 章の RF-19: Admin のモジュール構成の `shared/ui` の表に `StateBlock` のスロットを書き足す)
- Admin のフロントエンド設計: `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`・`ui-admin-frontend-module-structure-v0.9.md`
- 申し送り: `docs/v0.x/system-design/api/api-base-design-v0.9.md` の HO-96・HO-98・HO-101
- 調査: `agent_tasks/20261208_create_search_view_design/research/`(R1 ビルドと型生成、R3 外部仕様)
