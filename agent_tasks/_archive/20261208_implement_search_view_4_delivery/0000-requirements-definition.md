# 20261208_implement_search_view_4_delivery

> 要件定義の下書き(メインエージェントが設計書から作成。2026-12-08)。着手前にユーザーが確認・修正する。
>
> 2026-12-11 更新(ユーザーの指示でメインエージェントが反映): タスク `20261209_improve_search_view_design` で Search View の設計が v0.2 に改訂された。フロントエンド設計 v0.2 は Nginx・Dockerfile(3.4・3.5)を変えていない。v0.2 でキャラクターの画像(ハッシュ付きの jpg)が `/search/assets/` に加わるので、配信の確認に含める(SFE v0.2 3.8)。
>
> 2026-12-13 更新(ユーザーの指示でメインエージェントが反映): タスク 1(土台)が PR #114 でマージされ、ST-2 のうちビルド段の `COPY`(`vite.search.config.ts`・`vite.shared.ts`)は済んだ。「具体的にやること」の ST-2 を、残りに書き直した(A v0.9 の HO-97 にも記載。出典: タスク 1 の `0013`)。

## 順番(前タスク・後続タスク)

| # | タスク | 前タスク(着手条件) |
| --- | --- | --- |
| 1 | `20261208_implement_search_view_1_foundation`(土台) | `20261208_create_search_view_design`(マージ済み) |
| 2 | `20261208_implement_search_view_2_ui`(画面の実装) | 1 のマージ |
| 3 | `20261208_implement_search_view_3_nginx_log_query`(Issue #99) | なし(1・2 と並行できる)。4 より前に終える→実施しないことになった |
| **4** | **`20261208_implement_search_view_4_delivery`(本タスク。配信)** | **2 と 3 のマージ** |

- **前タスク**: `20261208_implement_search_view_2_ui`(画面が完成していること)と `20261208_implement_search_view_3_nginx_log_query`(Issue #99。検索語がアクセスログに残らないこと)。**両方のマージ後に着手する。**
- **後続タスク**: なし(本タスクで Search View の提供が始まる)。

## 背景・目的

Search View を本番の `web`(Nginx)から `/search/` で配信し、`/` の行き先を `/admin/` から `/search/` に切り替える(確定 VG1-5)。画面がない状態で `/` を切り替えると 404 になるため、Nginx(ST-1)と Dockerfile(ST-2)を同じ変更で入れる(フロントエンド設計書 3.4・3.5・16 章。A v0.9 の HO-97)。

## 要件

### 現状(As-Is)

- `web` は Admin View だけを配信し、`/` は `/admin/` に 302 している。
- Search View は開発サーバー上でだけ動く(タスク 2)。

### あるべき姿(To-Be)

- `web` のイメージが Search View を `/search/` で配信し、`/` は `/search/` に 302 する。Admin View は `/admin/` で引き続き使える。

### 具体的にやること

- ST-1: `apps/web/nginx/default.conf`(`= /search` の 301、`/search/`・`/search/assets/` の location、`= /` の 302 の行き先を `/search/` に)(SFE 3.4)
- ST-2: `apps/web/Dockerfile`・`.dockerignore`(SFE 3.5)。ビルド段の `COPY`(`vite.search.config.ts`・`vite.shared.ts`)はタスク 1 で済んでいる。**残り**: 配信段の `COPY --from=…`(`dist-search` → `/usr/share/nginx/html/search`)、`.dockerignore` の `dist-search/` の除外と冒頭コメントの更新
- 配信の完了条件(SFE 16 章)を、ビルドした `web` の Docker イメージで確認する。`/search/assets/` の確認には、v0.2 のキャラクターの画像(ハッシュ付きの jpg)も含める(SFE v0.2 3.8)。確認の手段(手動の手順か、スクリプト・CI のジョブか)を決める
- 関連設計書・README の追従(HO-97 の状態、Admin のフロントエンド設計 E の Nginx の現状の記述など)
- 既存の CI ジョブ(`admin-real-backend` など)が `/` の行き先の変更で影響を受けないか確認する

## 対象範囲

- `apps/web/nginx/default.conf`・`apps/web/Dockerfile`・`.dockerignore`
- 配信の確認の手順またはスクリプト・CI
- 関連設計書・README

## スコープ外

- Search View の画面の変更(タスク 2)
- アクセスログの設定(タスク 3 で済んでいる前提)
- Admin View から Search View への導線(HO-95)
- ヘルスチェックの変更(`/admin/` のまま。SFE 3.4)

## 制約・前提条件

- タスク 2・3 がマージ済みであること。
- 長い URL の HTML 取得が Nginx の 414 になるのは既知の制約(機能設計書 3.6)。MVP では Nginx の上限を変えない。

## 完了条件

- [ ] 配信の完了条件(SFE 16 章の 6 項目)をすべて確認した: `/` → `/search/` の 302、`/search/` の HTML、`/search/assets/` の JS・CSS・画像、`/admin/`(ヘルスチェックを含む)、クエリ付きの `/search/` の直接表示、長い URL の 414
- [ ] Docker 経由で Search View が動作する(検索・プレビュー)
- [ ] 関連設計書・README が更新されている
- [ ] レビューの指摘が解消され、PR の `ci-result` が成功している

## 成果物

- Nginx・Dockerfile の変更、配信の確認の手順またはスクリプト、設計書・README の更新

## 補足・参考情報

- フロントエンド設計書: `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md`(3.4・3.5・16 章)と差分版 `ui-search-frontend-v0.2.md`(3.8 の画像の配信)
- Docker 経由の動作確認の見た目は UI 仕様 v0.2(`docs/v0.x/ui-design/search-view-v0.2.md`)。今のデータソースは `url` を書かないので、タイトルはリンクにならない(機能設計 v0.2。正しい動き)
- API 共通設計: `docs/v0.x/system-design/api/api-base-design-v0.9.md`(2.2 の `/search/…`・`/` の行、HO-97)
- Admin のフロントエンド設計: `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`(3.3・3.5)
