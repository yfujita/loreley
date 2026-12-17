# 20261208_implement_search_view_2_ui

> 要件定義の下書き(メインエージェントが設計書から作成。2026-12-08)。着手前にユーザーが確認・修正する。
>
> 2026-12-11 更新(ユーザーの指示でメインエージェントが反映): タスク `20261209_improve_search_view_design` で、Search View のデザインと機能が v0.2 に改訂された(白い地・中央の列・キャラクター・青いタイトル・`url` が http(s) のときタイトルを原文へのリンクに)。UI 仕様・機能設計・フロントエンド設計は v0.2 が最新(差分版。v0.1 → v0.2 の順に読む)。プロダクト設計は v0.22。
>
> 2026-12-13 更新(ユーザーの指示でメインエージェントが反映): タスク 1(土台)が PR #114 でマージされた。「現状(As-Is)」に作られたものを、「具体的にやること」に申し送りを書き足した(出典: タスク 1 の `0013-phase10-task-review.md`・`0014-pr-review-fixes.md`。詳細は `agent_tasks/20261208_implement_search_view_1_foundation/`)。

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

- タスク 1 のマージ後、空の Search の画面と、ビルド・型生成・テストの土台がある(`npm run dev:search`、ポート 5174、`/search/`)。作られたもの:
  - `src/search/`: `index.html`・`main.ts`、`app/{App.vue,router.ts,setupVuetify.ts}`、`pages/SearchPage.vue`(`.sr-only` の `h1` だけ)、`api/{client.ts,responseShapes.ts,index.ts,generated/}`(単体テストつき)
  - 共通部: `vite.shared.ts`・`vite.search.config.ts`、HTTP の共通処理(`shared/api/`)、`StateBlock` の `illustration` スロット、`statusMaps` の `document`、アイコン(`mdiChevronUp`・`mdiMagnify`)
  - 検査: ESLint の依存規則 SR-1〜SR-10(テストへの SR-1・SR-2 と、`tests/support/shared/` の Search への依存の禁止、`src/admin|search` のテストの `../api/…` の相対 import の禁止を含む)、Search の E2E のプロジェクト `search-chromium`(ポート 15174。スモーク 2 件)、`gen:api:check` の Search 対応、CI の確認(`ci.yml` の変更は不要)
  - **未作成**: `app/setupQuery.ts`・`queries/`・`lib/`・`components/`・`composables/`・`tests/support/search/`
- 画面(Q1 検索・結果、Q2 本文プレビュー)は未実装。

### あるべき姿(To-Be)

- Q1(検索・結果)と Q2(本文プレビュー)が、UI デザイン仕様書 v0.2 とモック v0.2 のとおりに動く。
- フロントエンド設計書のテスト方針(Vitest・E2E)のテストがある。

### 具体的にやること

- Q1: キーワード検索、データソースによる絞り込み(SEP-03)、件数・スコア・要約・関連箇所・出典の表示、ページ番号、検索条件の URL への反映(`q`・`source`・`page`)と復元・正規化・範囲外の補正、ローディング・0 件・未入力・未登録・各種エラーと再試行(機能設計書 3・4 章、UI 仕様 5 章)
- Q2: 本文プレビュー(ダイアログ、続きの読み込み、エラー)(UI 仕様 6 章)
- v0.2 の画面構成(UI v0.2 4・5 章、SFE v0.2 4.3): 未入力は中央に大きな検索欄、検索後は上部バー(ロゴ+検索欄)と中央の列(720px)。`header` の `form` を作り直さずに `data-view` で切り替える。シェル・検索フォーム・結果の一覧の幅の切り替えは CSS のメディアクエリだけ(本文プレビューの `VDialog` の `fullscreen` は `useDisplay` の `width` でよい。SFE-P-36)
- 見た目(UI v0.2 10 章、SFE v0.2 4.4): 白い地、タイトルの青 `#1A0DAB`。Search 専用の値は Search のアプリの全体に効く CSS のカスタムプロパティ(`--q-title`)に置き、共有のテーマは書き換えない(SFE-P-35)
- キャラクター(UI v0.2 1.4・5.8・5.9、SFE v0.2 3.8・12.4): 画像 5 点を `src/search/assets/mascot/` に置いて静的に import する。未入力の画面のキャラクターと、状態ブロック(0 件・未登録・エラー・404)の顔(`StateBlock` の `illustration` スロット。スロットはタスク 1 で追加)
- タイトルのリンク(機能設計 v0.2 3.4.1・3.4.2、SFE v0.2 3.7、UI v0.2 5.6.1): `url` が `http:`・`https:` の URL として解析できるとき、タイトルを原文へのリンクにする(`target="_blank"`・`rel="noopener noreferrer"`、`href` は解析結果、読み上げ「(別タブで開く)」)。判定は純粋関数 `search/lib/externalLink.ts`。プレビューの見出し・出典の行はリンクにしない
- レスポンシブ(375・768・1024・1280px。1024px は v0.2 の 2 段の上部バーの確認。SFE v0.2 8 章の表の 9・9.2)・アクセシビリティ(UI 仕様 7・8 章)
- テスト: Vitest(単体・部品。SFE 9.1)、E2E(`tests/e2e/search/`。SFE 9.2)。v0.2 の追加(機能設計 v0.2 9 章のテストの観点、SFE v0.2 9.1・9.2): リンクにする/しない判定の境界、`a` 要素の属性、タイトルとプレビューの見出しの色、`form` を作り直さないこと
  - 今のデータソース(ファイルシステム)は `url` を書かない(`url=None`)ので、実データではタイトルはリンクにならない。リンクの実装とテストはフィクスチャ(モック)のデータで行う(VR-8)
- タスク 1 からの申し送り(出典: タスク 1 の `0013`・`0014`):
  - `main.ts` に `setupQuery` を足すとき、起動順序のテスト(`configureSearchApiClient` が最初に呼ばれること)を足す。`setupVuetify.test.ts` は任意
  - 応答の形の表と `openapi/search-v1.json` の契約テスト(冒頭で共通ヘルパーを `tests/support/shared` に出す)
  - `src/shared/api/fetchWithTimeout.test.ts` と `src/shared/ui` のテスト 8 件は Admin のテスト補助(`fetchStub`・`mountInLayout`)に依存している。`src/shared` のテストへの R1(`tests-src-shared` ゾーン)を掛けるには、補助を `tests/support/shared/` へ移す(Admin のテストに広く影響するので、要否を決める)
  - `validateSuccessResponse` の共通化は優先度が低い(両方に同じ修正を繰り返すようになったら検討)。`search/api` の応答検証は、描画が前提とする項目・型(`digest` の要素が文字列であることなど)を確認して必要な分だけ足す
  - `signal` は `Request` 経由で渡る(`fetch` を差し替えるテストや interceptor では `request.signal` を見る)。公開口 `@/search/api` は SDK 関数と `client` を出していないので、SEP-02 の手書き `infiniteQueryOptions` に `fetchDocument` が要るかを判断する
  - `.sr-only` の `h1` は `toBeVisible` が通る(見た目で隠れていることの検証には使えない)。`SearchPage.vue` の `h1` を画面の実装で置き換える
  - SR-8 は `search/components` での `vue-router` を禁止していない(SFE の本文に従う。理由欄は「R7 と同じ」で食い違う)。URL との同期の処理は composables・pages に置く。204・205 は Admin と同じく `invalid_response` とした
  - 作る `tests/support/search/` は `e2e-testing.md` の記述(現在形)と合わせる。依存規則のゾーンは `eslint.config.js`(新しいディレクトリは `sourceZones` に足す)。`shared/api` を `src/admin|search` のテストで相対 import するとルールが誤検出する(`@/shared/api/…` を使う)
- 実装時の確認・実測: 本文プレビューの描画性能(HO-99)、Vuetify 4.3.4 での UI 仕様 11.3 の 5 項目(HO-101 の (4))、`str.isspace()` の集合の一致(HO-101 の (6)。SFE-U-10)、日本語の見出しの文節での改行(UI 7 章)
- v0.2 の実装時の確認: UI v0.2 11.3 の 6〜11、SFE-U-6・12・15、SF-U-9 (a)〜(c)、`header` の banner ランドマーク、Safari・Firefox での表示(`:has()`・コンテナクエリ)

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

- [ ] Q1・Q2 が開発サーバー上で UI 仕様 v0.2 どおりに動く(全状態。タイトルのリンクはフィクスチャのデータで確認)
- [ ] Vitest・E2E が通り、テスト方針(SFE 9 章)の範囲を満たす
- [ ] HO-99・HO-101 の該当項目の確認結果が記録されている
- [ ] レビュー(code-reviewer・test-reviewer・web-ui-reviewer)の指摘が解消されている
- [ ] PR の `ci-result` が成功している

## 成果物

- `apps/web/src/search/` の実装
- Search の単体・部品・E2E のテスト

## 補足・参考情報

- 機能設計書: `docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md` と差分版 `ui-search-functions-v0.2.md`
- UI デザイン仕様書・モック: `docs/v0.x/ui-design/search-view-v0.1.md` と差分版 `search-view-v0.2.md`、モックは `mockups/search-view-v0.2.html`(画像 `mockups/assets/search-view/`)、デザインシステム `design-system-v0.3.md`(v0.1・v0.2 と重ねて読む。v0.2 の Search でも変えない)
- フロントエンド設計書: `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` と差分版 `ui-search-frontend-v0.2.md`
- プロダクト設計: `docs/v0.x/product-design/product-design-v0.22.md`(1.5・4.6)
- 改訂の経緯: `agent_tasks/20261209_improve_search_view_design/`(ユーザーの決定 VR-1〜16、外部調査 `research/link-and-asset-specs.md`)
- Search API: `docs/v0.x/system-design/api/search/search-api-v0.2.md`
- 申し送り: A v0.9 の HO-99・HO-100・HO-101
