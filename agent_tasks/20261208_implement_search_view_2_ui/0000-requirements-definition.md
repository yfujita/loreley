# 20261208_implement_search_view_2_ui

> 要件定義の下書き(メインエージェントが設計書から作成。2026-12-08)。着手前にユーザーが確認・修正する。

## 順番(前タスク・後続タスク)

| # | タスク | 前タスク(着手条件) |
| --- | --- | --- |
| 1 | `20261208_implement_search_view_1_foundation`(土台) | `20261208_create_search_view_design`(マージ済み) |
| **2** | **`20261208_implement_search_view_2_ui`(本タスク。画面の実装)** | **1 のマージ** |
| 3 | `20261208_implement_search_view_3_nginx_log_query`(Issue #99) | なし(1・2 と並行できる)。4 より前に終える |
| 4 | `20261208_implement_search_view_4_delivery`(配信) | 2 と 3 のマージ |

- **前タスク**: `20261208_implement_search_view_1_foundation`。そのマージ後に着手する(Search のビルド・型生成・依存規則・E2E のプロジェクトが前提)。
- **後続タスク**: 4(配信)は本タスクと 3 のマージ後に着手する。

## 背景・目的

利用者向けの検索画面 Search View を、確定済みの設計(機能設計・UI デザイン仕様・モック・フロントエンド設計)のとおりに実装する。本タスクでは開発サーバー上で動く画面とテストまでを作り、本番の配信はタスク 4 で行う。

## 要件

### 現状(As-Is)

- タスク 1 の完了後、空の Search の画面と、ビルド・型生成・テストの土台がある。
- 画面(Q1 検索・結果、Q2 本文プレビュー)は未実装。

### あるべき姿(To-Be)

- Q1(検索・結果)と Q2(本文プレビュー)が、UI デザイン仕様書とモックのとおりに動く。
- フロントエンド設計書のテスト方針(Vitest・E2E)のテストがある。

### 具体的にやること

- Q1: キーワード検索、データソースによる絞り込み(SEP-03)、件数・スコア・要約・関連箇所・出典の表示、ページ番号、検索条件の URL への反映(`q`・`source`・`page`)と復元・正規化・範囲外の補正、ローディング・0 件・未入力・未登録・各種エラーと再試行(機能設計書 3・4 章、UI 仕様 5 章)
- Q2: 本文プレビュー(ダイアログ、続きの読み込み、エラー)(UI 仕様 6 章)
- レスポンシブ(375・768・1280px)・アクセシビリティ(UI 仕様 7・8 章)
- テスト: Vitest(単体・部品。SFE 9.1)、E2E(`tests/e2e/search/`。SFE 9.2)
- 実装時の確認・実測: 本文プレビューの描画性能(HO-99)、Vuetify 4.3.4 での UI 仕様 11.3 の 5 項目(HO-101 の (4))、`str.isspace()` の集合の一致(HO-101 の (6)。SFE-U-10)、日本語の見出しの文節での改行(UI 7 章)

## 対象範囲

- `apps/web/src/search/`、Search のテスト(`tests/support/search/`・`tests/e2e/search/`)

## スコープ外

- Nginx・Dockerfile・`/` の行き先の変更(タスク 4)
- アクセスログの対策(タスク 3)
- Search API の変更
- 将来拡張(文書形式・更新日の絞り込み、ハイライトなど。機能設計書 2 章)
- Admin View から Search View への導線(HO-95)

## 制約・前提条件

- 機能設計書・UI 仕様・モック・フロントエンド設計の確定事項に従う。変える必要が出たら理由を整理してユーザーの承認を得る(HO-99 の上限の案など)。
- Admin View の振る舞いを変えない。
- 外部 CDN などへの実行時の依存を持たない。

## 完了条件

- [ ] Q1・Q2 が開発サーバー上で UI 仕様どおりに動く(全状態)
- [ ] Vitest・E2E が通り、テスト方針(SFE 9 章)の範囲を満たす
- [ ] HO-99・HO-101 の該当項目の確認結果が記録されている
- [ ] レビュー(code-reviewer・test-reviewer・web-ui-reviewer)の指摘が解消されている
- [ ] PR の `ci-result` が成功している

## 成果物

- `apps/web/src/search/` の実装
- Search の単体・部品・E2E のテスト

## 補足・参考情報

- 機能設計書: `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md`
- UI デザイン仕様書・モック: `docs/v0.x/ui-design/search-view-v0.1.md`・`mockups/search-view-v0.1.html`、デザインシステム `design-system-v0.3.md`(v0.1・v0.2 と重ねて読む)
- フロントエンド設計書: `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md`
- Search API: `docs/v0.x/system-design/api/search/search-api-v0.2.md`
- 申し送り: A v0.9 の HO-99・HO-100・HO-101
