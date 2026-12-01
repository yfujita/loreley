# 0002 README 作成

## 実施内容

- プラン(0001)をユーザーが承認。未実装モジュールは概要に 1 行だけ触れ、表に載せない案と、実機起動の実施もユーザーが了承した。
- ルート `README.md` を、要件の仮構成どおり 3 章(プロジェクト概要・Quick Start・サービス構成)で作成した。66 行。
- 実機検証: 別プロジェクト名 `loreley-readme` で `docker compose up -d --build` を実行(`CRAWLER_DOCUMENTS_DIR` はスクラッチパッドのサンプル)。全サービスが healthy になり、Admin View(Playwright)で、データソース登録(`sample`、パス `/data/documents/sample`、TTL 30・しきい値 20・最小件数 10)→「クロール起動」→ ジョブ「成功」→ `loreley-documents` に 1 件、を確認した。確認後は `down -v` で自分のプロジェクトだけ削除した。既存コンテナはなく、ポートの競合もなかった。
- `document-reviewer` でレビュー。Critical・Important はなし。Suggestion のうち次の 4 点を反映した。
  - 再起動時も `CRAWLER_DOCUMENTS_DIR` を指定する(または `.env` に書く)注記
  - `--wait` を使わない理由(compose v2.3.3 で戻らない)
  - Linux の `vm.max_map_count`、メモリは「推奨」に修正
  - 停止ブロックに `cd deploy/compose`
- 反映しなかった Nitpick: `opensearch-init` の表への追記、入力例の補足、取り込める形式の記載(簡潔さを優先)。

## 変更したファイル

- `README.md`(新規記載)

## 判断・理由

- 手順や UI の表記は、実機と `apps/web/src` の実コードで確認できたものだけを書いた。Linux の `vm.max_map_count` は `deploy/compose/README.md` が「未確認(Mac でのみ実施)」としているので、「必要な場合がある」と書いた。
- task-reviewer は、プランどおり省略した(成果物が README 1 ファイルで、document-reviewer で足りる)。

## 未対応事項

- なし。反映後の README の再レビューは実施していない(軽微な文言の追加のため)。
