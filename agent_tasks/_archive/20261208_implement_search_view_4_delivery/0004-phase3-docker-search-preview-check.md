# フェーズ 3: Docker 経由の検索・プレビューの確認

- 日付: 2026-12-17
- ブランチ: `feature/search-view-delivery`

## 実施した作業

ユーザーの開発用スタックや他のプロジェクト(Fess など)に触れないよう、別プロジェクト名・別ポートの compose で確認した。

- 起動: `deploy/compose` で `docker compose -p loreley-delivery-check up -d --build`(約 1.5 分)。環境変数は `OPENSEARCH_HOST_PORT=19200`・`INDEXER_HOST_PORT=18000`・`WEB_HOST_PORT=18090`・`CRAWLER_DOCUMENTS_DIR=<scratch の delivery-docs>`・`LORELEY_CRON_TIMEZONE=Asia/Tokyo`。起動前に 3 つのポートが空いていることを `lsof` で確認した。`up --wait` は使わず、`ps` で全サービスの healthy(opensearch-init は exited 0)を待った。
- データ: scratch に md を 3 件(`manual/vacation.md`・`manual/expense.md`・`notes/deploy.md`。others が読める権限)。`web` 経由の Admin API(`POST /api/admin/v1/sources`)でデータソース `manual`・`notes`(`file_system`)を登録し、`POST …/crawl-jobs` で起動した。2 ジョブとも `succeeded`。
- 確認(ブラウザ: playwright-cli。`web` 経由の `http://127.0.0.1:18090`)。

| 確認 | 結果 |
| --- | --- |
| `GET /` | `/search/` に遷移。タイトル「文書を検索 - Loreley」 |
| 未入力の画面 | 検索ボックス・データソースの選択・案内文。キャラクターの jump 画像(`mascot-jump-C7jOmlvC.jpg`)が読み込めた(`naturalWidth > 0`) |
| キーワード検索(「休暇」) | URL が `/search/?q=…` になり、`vacation.md` が 1 件。出典 `manual`・パス・更新日・関連箇所・スコア。タイトルはリンクにならない(データソースが `url` を書かないため。機能設計 v0.2 の正しい動き) |
| プレビュー | 「本文をプレビュー」でダイアログが開き、本文と「本文の終わりです(92 文字)」が出る。閉じる・Escape で閉じられる |
| 0 件(`q=zzzxxqq`) | 「条件に合う文書は見つかりませんでした」。顔の画像(`mascot-face-think-BAFlvQwX.jpg`)が読み込めた |
| データソースの絞り込み(`?q=手順&source=notes`) | `deploy.md` だけ(絞り込みなしでは `deploy.md`・`vacation.md` の 2 件) |
| クエリ付きの直接表示・再読み込み | 検索語 `手順`・データソース `notes` が復元され、同じ結果 |
| `/admin/` | Admin View(「ダッシュボード - Loreley 管理」)が開き、`web` が「正常」 |
| コンソール | エラー 0・警告 0 |

スクリーンショット(scratch。一時置き場のため、消えうる): `/private/tmp/claude-501/s/389917872457/scratchpad/shots/01-empty.png`・`02-results.png`・`03-preview.png`・`04-zero.png`・`05-admin.png`。

- 片付け: `docker compose -p loreley-delivery-check down -v`、scratch のデータを `/bin/rm -rf`、確認用イメージ `loreley-web:delivery-check` を削除した。コンテナ・ボリューム・ネットワークの残りがないことを確認した。

## 判断・設計上の理由

- `web-ui-reviewer` は使わず、メインが確認した(`0001` のユーザー判断 Q2)。画面のコードを変えていないため。
- 画面の見た目・操作(0 件の顔の画像を除く他の状態、モバイル幅など)は、タスク 2 のレビューで確認済みなので、ここでは配信を経由した動作に絞った。
- 検索・プレビューのデータは 3 件のみ。ページ送り・大量の結果の描画は、配信とは関係しないので確認していない。

## 未対応事項・次にやること

- フェーズ 4: 設計書・README の追従(`document-writer`)。フェーズ 2(`0003`)の手順を `apps/web/README.md` に載せる。
- フェーズ 5: lint・format と、ローカルの回帰確認(ポート 9200・8000・8001・8080・8090 は空き)。
