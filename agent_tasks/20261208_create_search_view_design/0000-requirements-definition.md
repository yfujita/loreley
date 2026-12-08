# 20261208_create_search_view_design

## 背景・目的

利用者向けの Search View の実装に向けて、UI デザインとシステム設計(機能設計・フロントエンド設計)を作成する。

Search API の設計・実装は完了しているが、Search View は機能・デザイン・フロントエンド設計のいずれも未作成である。Admin View で作った設計・デザインシステム・`apps/web/` の構成を踏まえ、Search View の実装を始められる状態にする。

## 要件

### 現状(As-Is)

- プロダクト設計(4.6 Web UI)に Search View の機能の大枠だけがある。
  - キーワード検索と検索結果の一覧
  - 要約・関連箇所・出典(パスまたは URL)の表示。原文への遷移は提供せず、パスの表示にとどめる
  - 必要に応じた本文プレビュー
- Search API は設計・実装済み(`docs/v0.x/system-design/api/search/`、`apps/api/`)。
- Admin View は設計・実装済み。デザインシステムは Admin・Search で共有する前提になっている。
- Search View の置き場(URL)、Admin View と同じビルドにするか別の SPA にするかは未決(FARC-U-17 / BAPI-U-4)。`web` の Nginx の `/` は暫定で `/admin/` に 302 している。

### あるべき姿(To-Be)

- Search View の機能(MVP と将来拡張の区分)が明確になっている。
- Search View の UI デザイン仕様・ワイヤーフレーム・静的 HTML モックがあり、見た目と画面の振る舞いが決まっている。
- Search View のフロントエンド設計(アーキテクチャ・モジュール構成)があり、実装を始められる。
- Admin View・デザインシステム・`apps/web/` の既存構成との関係(共有するもの・分けるもの)が明確になっている。

### 具体的にやること

- 既存設計の確認(プロダクト設計、Search API 設計、Admin View の機能設計・UI デザイン・フロントエンド設計、デザインシステム、`apps/web/` の実装)
- Search View の機能設計(MVP と将来拡張の区分)
  - 検索(キーワード、データソース・文書形式・更新日による絞り込み、件数・ページング)
  - 検索結果の表示(タイトル・要約・関連箇所・出典・スコアなど)
  - 本文プレビュー(範囲指定の取得)
  - 検索条件の URL への反映(共有・再読み込み)の要否
- UI デザインの検討と、UI デザイン仕様書・ワイヤーフレーム・モックの作成
  - ローディング・エラー・0 件・空状態、レスポンシブ、アクセシビリティ
- フロントエンド設計の作成
  - Search View の置き場(URL)と、Admin View と同じビルドにするか別の SPA にするか(FARC-U-17 / BAPI-U-4 の解消)
  - ディレクトリ・モジュール構成、Admin View との共有部分(`apps/web/src/shared/` など)の扱い
  - 画面と Search API の対応関係
  - Nginx の配信方針(`/` の暫定 302 の扱いを含む)
  - テストの方針(Unit・コンポーネント・E2E)
- Search API の設計・実装に変更が必要な事項があれば整理する(このタスクでは変更しない)
- 作成した設計書・デザインのレビュー

## 対象範囲

- `docs/v0.x/ui-design/`(Search View の UI デザイン仕様・モック)
- `docs/v0.x/system-design/`(Search View の機能設計・フロントエンド設計)
- 必要に応じた関連設計書の追従改訂(Admin View のフロントエンド設計の未決事項の解消など)

## スコープ外

- Search View の実装
- Search API・MCP Server の設計変更・実装
- Admin View のデザイン・機能の変更
- Chat View(将来拡張)
- 認証・認可
- Dockerfile・Nginx 設定・compose の実装変更

## 制約・前提条件

- 既存のプロダクト設計・システム設計・デザインシステムに準拠する。変更が必要なら理由と影響範囲を整理して承認を得る。
- 技術スタックは Admin View と同じものを基本とする(Vue 3・TypeScript・Vite・Vuetify・Vue Router・TanStack Vue Query・Hey API・Vitest・Playwright)。
- Search View は Search API だけを使い、OpenSearch などに直接アクセスしない。
- 原文への遷移は提供しない(プロダクト設計 4.6)。
- 外部 CDN などへの実行時の依存を持たない。
- MVP として簡潔にし、要件にない機能や過度な抽象化を入れない。
- 重要なデザイン判断・設計判断はユーザーの承認を得る。

## 完了条件

- [ ] Search View の機能(MVP と将来拡張の区分)が設計書になっている
- [ ] Search View の UI デザイン仕様書とモックがある
- [ ] Search View のフロントエンド設計(アーキテクチャ・モジュール構成)がある
- [ ] Search View の置き場とビルド構成(FARC-U-17 / BAPI-U-4)が決まっている
- [ ] 既存設計との不整合・未決事項・申し送り事項が整理されている
- [ ] 設計書・デザインのレビューが完了し、対応が必要な指摘が解消されている

## 成果物

文書の分け方・ファイル名はプラン作成時に決める。想定は次のとおり。

- UI デザイン仕様書: `docs/v0.x/ui-design/search-view-v0.1.md`
- 静的 HTML モック: `docs/v0.x/ui-design/mockups/search-*.html`
- 機能設計書・フロントエンド設計書: `docs/v0.x/system-design/ui-search/` 配下
- 必要に応じた関連設計書(デザインシステム、Admin View のフロントエンド設計など)の追従改訂

## 補足・参考情報

- プロダクト設計: `docs/v0.x/product-design/`(4.4 Search API、4.6 Web UI)
- Search API 設計: `docs/v0.x/system-design/api/search/`
- API 共通設計: `docs/v0.x/system-design/api/api-base-design-v0.x.md`
- Admin View 機能設計: `docs/v0.x/system-design/ui-admin/`
- Admin View フロントエンド設計: `docs/v0.x/system-design/ui-admin/frontend/`(1.3 Search View との境界、FARC-U-17)
- UI デザイン仕様・デザインシステム・モック: `docs/v0.x/ui-design/`
- Web UI の実装: `apps/web/`
- Search API 実装時の申し送り: `agent_tasks/_archive/20261207_implement_search_api/STATUS.md`
- 参考にした過去タスク(Admin View は 3 タスクに分けて実施した): `agent_tasks/_archive/20261121_create_ui_admin_system_design/`、`20261121_create_admin_design/`、`20261126_create_admin_ui_system_design/`
