# フェーズ 1・2: Nginx・Dockerfile・.dockerignore の変更と、配信の完了条件の確認

- 日付: 2026-12-17
- ブランチ: `feature/search-view-delivery`(基準 `250c971`)

## 実施した作業

### フェーズ 1(ST-1・ST-2)

- `apps/web/nginx/default.conf`
  - 冒頭コメントに Search View を足した。`= /` の行き先を `/search/` にし、「暫定」のコメントを直した。
  - `= /search`(301 `/search/`)、`/search/`(`try_files $uri /search/index.html;`・`no-cache`)、`/search/assets/`(`try_files $uri =404;`・`immutable`・gzip。Admin と同じ設定)を足した。
  - 変えていないもの: `absolute_redirect off`、`location / { return 404; }`、Admin の location、`/api/`、アクセスログ、`large_client_header_buffers`。
- `apps/web/Dockerfile`: 冒頭コメントと、配信段の `COPY --from=builder /app/dist-search /usr/share/nginx/html/search`(注記つき)。HEALTHCHECK は `/admin/` のまま。
- `apps/web/.dockerignore`: 冒頭コメントの `COPY` の列挙に `vite.search.config.ts`・`vite.shared.ts` を足し、`dist-search/` を除外に足した。
- 確認: `docker build -t loreley-web:delivery-check apps/web` が成功(約 2 分)。`nginx -t` が成功。

### フェーズ 2(配信の完了条件。SFE 16 章)

`docker run -d -p 127.0.0.1:18091:80`(`/api/` は使わない。起動前に 18091 が空きであることを `lsof` で確認)。結果:

| # | 確認 | 結果 |
| --- | --- | --- |
| 1 | `GET /` | `302 Moved Temporarily`、`Location: /search/`(相対) |
| 2 | `GET /search/` | 200、`text/html`、`Cache-Control: no-cache`。`<title>文書を検索 - Loreley</title>`。`/search/assets/index-BBU5XymI.js`・`index-B4OtA56v.css` を参照 |
| 3 | JS・CSS | 200、`Cache-Control: public, max-age=31536000, immutable`、`Accept-Encoding: gzip` で `Content-Encoding: gzip` |
| 3 | キャラクターの jpg 5 点(JS が参照する名前と `dist-search/assets` の一覧が一致) | すべて 200、`image/jpeg`、`immutable`(`mascot-face-pout-CX1nyZbO`・`face-smile-DtAgyvUy`・`face-surprised-DHhFRYmW`・`face-think-BAFlvQwX`・`mascot-jump-C7jOmlvC`) |
| 4 | `GET /admin/` | 200、`<title>Loreley Admin</title>`、`no-cache`。`/admin/assets/` の JS も 200。コンテナのヘルスチェックは `healthy` |
| 5 | `GET /search/?q=…&source=a&page=2`(URL エンコード) | 200、`text/html`、本文は `/search/` の `index.html` と同一 |
| 6 | 256 文字の `source` を 50 件付けた `/search/?…`(URL 部 13,199 文字) | **414**。`large_client_header_buffers` は指定なし(既定 4 8k)で変更していない |

補足の確認:

- `/search` → 301 `Location: /search/`。`/search?q=x` も 301 `/search/` でクエリは落ちる(設計どおり。`/admin` と同じ。`0002` の 2 章)。
- `/search/foo/bar` → 200(`index.html` のフォールバック。許容済み)。
- `/search/assets/missing.js` → 404(`Cache-Control` なし)。
- `/index.html` → 404(既定ファイルは配信されない)。

片付け: 作成したコンテナ `loreley-delivery-check` だけを `docker rm -f` した。イメージ `loreley-web:delivery-check` は、フェーズ 3 の確認のあとで消す。

## 判断・設計上の理由

- Nginx・Dockerfile はプランどおり(SFE 3.4・3.5)。`/` の 302 と `dist-search` の配信を同じ変更で入れた(`/` だけ先に切り替えると 404 になるため)。
- `/search?…` のクエリが 301 で落ちることは、設計(Admin と同じ型)どおり。画面が作る URL は常に `/search/?…` なので受け入れた。コメントに理由を書いた。

## 未対応事項・次にやること

- フェーズ 3: 別プロジェクト名・別ポートの compose で、検索・プレビューをブラウザで確認する。
- フェーズ 4: 設計書・README の追従(このとき、フェーズ 2 の手順を `apps/web/README.md` に載せる)。
- ローカルのポート 9200・8000・8001・8080・8090 は、確認した時点ですべて空いていた(フェーズ 5 でローカルの結合テストを実行できる見込み)。
