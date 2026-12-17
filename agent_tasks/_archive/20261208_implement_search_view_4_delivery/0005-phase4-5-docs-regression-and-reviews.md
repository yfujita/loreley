# フェーズ 4・5 とレビュー: 設計書・README の追従、回帰確認、code-reviewer・document-reviewer

- 日付: 2026-12-17
- ブランチ: `feature/search-view-delivery`(基準 `250c971`)

## 実施した作業

### フェーズ 4: 設計書・README の追従(`document-writer`)

更新した文書(版は上げず、同一版内の更新。新しい設計判断・ID はない。過去の記録の文は取り消し線か追記で残した):

- `apps/web/README.md`: 古い記述(「Search の配信はまだしない」など)を直し、「`web` コンテナ」の節に「配信の確認(手動)」の手順を新設した(`0003` の確認を再現できる形。期待値の表と補足つき)。
- `deploy/compose/README.md`: `web` の役割・公開・イメージのビルドの記述(`/search/`・`/` の 302・`dist-search/`)。healthcheck(`/admin/`)は変えていない。
- `README.md`(ルート): 「まだ web から配信していない」を削除。「検索画面を使う」を `http://127.0.0.1:8090/search/` を開く形に。サービス構成の表の `web` に Search View。
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`: 冒頭の更新記録、2.2 の `/search/…`・`/` の行、10.4 の BAPI-U-4、9.2.17 の HO-97(対応済み。確認の手段と結果)。
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`: 冒頭の更新記録と、現状を書いた 9 か所への「2026-12-17 更新」の注記(「配信は Issue #99 の後」は HO-93 の取り下げで前提でなくなったこと、を含む)。
- `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.2.md`: 16 章に「配信(ST-1・ST-2)の実施」の段落(実施内容、確認の手段を手動にした理由、結果、#99 前提の取り消し)。v0.1 は変更していない。
- `document-writer` が見つけたが直さなかった古い記述: SFE v0.1 の「#99 が先」(3.4・16 章・申送-F-2・SFE-P-26)、A v0.9 の過去の追記の記録、E v0.7 の土台(ST-3〜8)の未反映、ルート README のサービス表で `api` に Search API がない点、`apps/web/README.md` 1 行目付近が Admin 中心の書き方である点。いずれも本タスクの範囲外(`0002` の 9 章)。

### 手順の実行確認(メイン)

`document-writer` は Docker を使わない指示だったので、書かれた手順を私が `apps/web/README.md` のとおりに実行した。`docker build`・`nginx -t`・`docker run`・6 項目の curl・ヘルスチェック(`healthy`)がすべて期待どおり(`0003` と同じ結果)だった。

- **誤りを 1 件見つけて直した**: 手順に「HEAD では gzip が付かないことがある」という注記があった(`document-writer` の推測で、実機未確認)。HEAD でも `Content-Encoding: gzip` が付くことを実機で確かめ、注記を削除した(関数 `h` は GET のままにした)。
- 片付け: コンテナ `loreley-delivery-check` とイメージ `loreley-web:delivery-check` を削除した。

### フェーズ 5: ローカルの回帰確認

- `cd apps/web && npm run lint && npm run format:check`: 成功。`npx prettier --check README.md`: 成功。
- `scripts/run-admin-real-backend-test.sh`(ポート 9200・8000・8001・8080・8090 が空きで、排他ロックもないことを確認してから実行): **8 件すべて成功**(32.9 秒、exit 0)。新しい Dockerfile で `web` をビルドして起動した状態で、Admin View が `/admin/` で動くこと(Dashboard の `web` の判定を含む)を確かめられた。後始末(`down -v`・data/ の削除)も済んだ。
- `scripts/run-api-integration-test.sh`(`it (api)`)は実行しなかった。理由: `it (api)` が見るのは `http://web:80/admin/` だけで(`/` は呼ばない)、上の `admin-real-backend` で同じ `web` のビルドと `/admin/` の healthy を確かめたため。PR の CI(`it (api)`)で確かめる。
- `npm run build`・`npm test`・ローカルの E2E は実行しなかった。理由: ソース(`src/` など)を変えていない。モック E2E は Vite の開発サーバーを使い、Dockerfile・Nginx を通らない(`.claude/rules/e2e-testing.md` の表のどの行にも当たらない)。全件は PR の CI が実行する。

### レビュー

- **code-reviewer**(`default.conf`・`Dockerfile`・`.dockerignore`。基準 `250c971`): Critical・Important なし(可)。指摘 3 件:
  - Suggestion(`/search?…` の 301 でクエリが落ちる): 対応しない。設計(SFE 3.4)どおりで、Admin の `= /admin` と同じ型。コメントに理由を書いてある。
  - Nitpick(Dockerfile 21 行の見出しコメントが `dist/` だけ): 直した(`dist/・dist-search/`)。
  - Nitpick(`.dockerignore` に `vite.search.config.ts.timestamp-*` がない): 足した。`blob-report/` も `.gitignore` にあって `.dockerignore` にないが、以前からの漏れで本タスクの範囲外なので足していない。
- **document-reviewer**(設計書 3 本・README 3 本): Critical なし。Important 1 件、Suggestion 6 件、Nitpick 2 件。事実との整合(0003・0004 との一致、確認していないことを確認済みと書いていないこと)は問題なしとされた。
  - Important(`deploy/compose/README.md:22` のサービス表の `web` に旧い説明): 直した。
  - Suggestion: 直した — 手順 3 の JS・CSS を 2 行に分けた。手順の前提のシェルとコマンドを書いた。末尾に開発用スタックとぶつからない方法を書いた。A の HO-97 の「PR は未作成」を削除した。E v0.7 の 12.3 の ID 台帳(FARC-P-2・40)は決定の記録なので追記しない旨を冒頭の更新記録に書いた。
  - Suggestion: **対応しない** — E v0.7 の注記の量・長さ(9 か所。どれも元の文の直後で、元の文は消していない。レビュアーも「許容できる」とした)。
  - Nitpick: **対応しない** — 注記内の「本タスク」の言い回し、A の 2.2 の時制(意味は通じる。レビュアーの判断も軽微)。

## 判断・設計上の理由

- 手順の誤りは、レビュアーが指摘していなかったが、実機での実行確認で見つけた。手動の手順を確認の手段にした以上、手順どおりに動くことの確認は欠かせないと判断した。
- E v0.7 の注記を削らなかったのは、新しい判断を足さない更新では、元の文を残して追記する流儀を優先したため。

## 未対応事項・次にやること

- コミット・push・PR の作成(`0002` の 6 章)。PR の CI(`ci-result`)の確認。
- `0000` の未コミットの変更(ユーザーが着手条件を直したもの)は、これまでの PR と同様にタスクのディレクトリに含める。
- タスクレビュー(`task-reviewer`)は、CI の確認の後に依頼する。
- 本タスクで直さなかった #99 前提などの記述の一覧は、`0002` の 9 章と上のとおり。
