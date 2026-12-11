# 20261208_implement_search_view_3_nginx_log_query

> 要件定義の下書き(メインエージェントが GitHub Issue #99 と設計書から作成。2026-12-08)。着手前にユーザーが確認・修正する。
>
> 2026-12-11 更新(ユーザーの指示でメインエージェントが反映): タスク `20261209_improve_search_view_design` で Search View の設計が v0.2 に改訂された。本タスクの対策範囲は変わらない(機能設計 v0.2 は 3.6 の URL への反映を変えていない)。v0.2 で足したタイトルの外部リンクは `rel="noopener noreferrer"` で、遷移先に Referer を送らない(機能設計 v0.2 3.4.2)。これは遷移先のサーバーのログの対策で、`web` のアクセスログの対策(本タスク)とは別。

## 順番(前タスク・後続タスク)

| # | タスク | 前タスク(着手条件) |
| --- | --- | --- |
| 1 | `20261208_implement_search_view_1_foundation`(土台) | `20261208_create_search_view_design`(マージ済み) |
| 2 | `20261208_implement_search_view_2_ui`(画面の実装) | 1 のマージ |
| **3** | **`20261208_implement_search_view_3_nginx_log_query`(本タスク。Issue #99)** | **なし**(1・2 と並行できる。番号順では 2 の後) |
| 4 | `20261208_implement_search_view_4_delivery`(配信) | 2 と 3 のマージ |

- **前タスク**: 必須の前タスクはない(`20261208_create_search_view_design` で対策範囲が確定済み)。
- **後続タスク**: 4(配信)は本タスクのマージが着手条件。**Search View の配信より前に必ず終える。**

## 背景・目的

GitHub Issue #99。社内文書の検索語は機密情報になりうる。`api` は検索語をログに出さない(SC 11.2)が、`web`(Nginx)はアクセスログの独自設定がなく、公式イメージの既定(`main` 形式)でクエリ文字列を含むリクエスト行と Referer を記録する(A v0.9 の HO-93。R2 で確認済み)。Search View の配信で `web` 経由の検索が始まる前に、検索語がログに残らないようにする。

## 要件

### 現状(As-Is)

- `apps/web/nginx/default.conf` に `access_log`・`log_format` の指定がなく、既定の `main` 形式で `$request`(クエリ文字列を含む)と `$http_referer` が標準出力(Docker のログ)に出る。
- Search View は検索条件を URL に反映する(確定 VG1-4)ため、Referer と `/search/?q=…` の HTML 取得の行にも検索語が入る。

### あるべき姿(To-Be)

- `web` のアクセスログに検索語(`q`)などのクエリ文字列・Referer の検索語が残らない。

### 具体的にやること

- `/api/` 配下のクエリ文字列を記録しない(`log_format` で `$uri` を使い `$request`・`$args` を出さない、など)
- Referer を記録しない、または Referer に検索語が載らないようにする(`$http_referer` を外す、Referrer-Policy を `no-referrer` にする、など)
- Search View の HTML 取得の行(`/search/?q=…`)のクエリ文字列も記録しない(`/search/` の location はタスク 4 で足すので、location によらず効く形にする)
- Admin API 側のクエリ(`rerun_of` など)・パスの値(`source_id`・`document_id` など)の扱いを確認する
- 確認の方法(結合テストまたは E2E で、アクセスログに検索語が出ないこと)を決めて実施する
- 設計書の追従(HO-93 の状態、E のアクセスログの記述など)

## 対象範囲

- `apps/web/nginx/default.conf`(必要に応じて Dockerfile・compose)
- 確認用のテスト
- 関連設計書(A v0.9 の HO-93、Admin のフロントエンド設計 E の Nginx の節)

## スコープ外

- `/search/` の location・`/` の行き先の変更(タスク 4)
- `api` のログの規則の変更
- BAPI-U-3・HO-76(Issue #12)

## 制約・前提条件

- Admin View の配信・ヘルスチェックを壊さない。
- タスク 4 も `default.conf` を変えるので、変更が衝突しないようにする(本タスクを先にマージする)。

## 完了条件

- [ ] `web` のアクセスログに、`/api/` のクエリ文字列・Referer の検索語・`/search/` のクエリ文字列が出ない
- [ ] 確認の方法が決まり、テストまたは手順で確認されている
- [ ] 関連設計書が更新されている
- [ ] レビューの指摘が解消され、PR の `ci-result` が成功している
- [ ] Issue #99 を PR で閉じる

## 成果物

- Nginx の設定の変更、確認用のテスト、設計書の更新

## 補足・参考情報

- GitHub Issue #99 と、そのコメント(Search View の設計で対策範囲に Referer と `/search/` の HTML 取得の行が加わった)
- A v0.9 の HO-93、機能設計書 3.6・7.2(申送案-c)(`docs/v0.x/system-design/ui-search/ui-search-functions-v0.1.md` と差分版 `ui-search-functions-v0.2.md`。v0.2 は 3.6 と申送案-c を変えていない。外部リンクの Referer は v0.2 の 3.4.2)
- 調査: `agent_tasks/20261208_create_search_view_design/research/nginx-access-log-query.md`(R2)
