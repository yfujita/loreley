# 作業プラン

- 日付: 2026-12-17
- 状態: **承認済み**(2026-12-17。ユーザー)
- 作成: `planner`(メインが保存)。Q1・Q2 の回答(`0001`)を反映済み。

## 1. 目的とゴール

`web`(Nginx)のイメージが Search View を `/search/` で配信し、`/` を 302 で `/search/` に向ける。Admin View は `/admin/` のまま使える(VG1-5・SFE 3.4・3.5、A の HO-97)。

受け入れ基準(`0000` の完了条件):

- [ ] 配信の完了条件 6 項目を、ビルドした `web` のイメージで確認した
  1. `GET /` が 302 で `Location: /search/`
  2. `GET /search/` が 200 で HTML
  3. `/search/assets/` の JS・CSS・jpg(キャラクター)が 200
  4. `/admin/` が 200、ヘルスチェックが healthy
  5. クエリ付きの `/search/?q=…` が 200 で HTML
  6. 長い URL が 414
- [ ] Docker 経由で検索・プレビューが動く(compose の全スタック)
- [ ] 関連設計書・README を更新した
- [ ] レビューの指摘が解消し、PR の `ci-result` が成功した

## 2. 確定事項・前提

- 確認の手段は**手動の手順**(README に記載。結果は作業記録)。動作確認は**メインが別 compose プロジェクト**で行う(`0001`)。
- Nginx の location は設計どおり(SFE 3.4)
  - `= /search` → `return 301 /search/;`
  - `/search/` → `try_files $uri /search/index.html;`・`Cache-Control: no-cache`
  - `/search/assets/` → `try_files $uri =404;`・`Cache-Control: public, max-age=31536000, immutable`・gzip(Admin と同じ)
  - `= /` → `return 302 /search/;`
- 変えないもの: `absolute_redirect off`、`location / { return 404; }`、`/api/`、Admin の location、HEALTHCHECK(`/admin/`)、アクセスログ、`large_client_header_buffers`(414 は既知の制約)。
- `/search?q=…`(末尾スラッシュなし)は 301 でクエリが落ちる。`return` はクエリを付けないため。`= /admin` と同じ扱いで受け入れる(画面が作る URL は常に `/search/?…`)。
- `/search/` 配下の `assets/` 以外の欠落は `index.html` の 200(Admin と同じ。A 2.2 で受け入れ済み)。
- 土台タスクで済んでいるもの: `.gitignore`・`.prettierignore`・ESLint の ignores の `dist-search/`、Dockerfile のビルド段の `COPY`。残りは配信段の `COPY --from`・`.dockerignore`・Nginx。
- 比較の基準: 実装開始時点の main(`250c971`)。作業ブランチ(例 `feature/search-view-delivery`)を切ってから始める。作業ツリーに `0000` の未コミット変更がある(PR に含めるかは、これまでの PR に合わせて決める)。
- ローカルのモック E2E は実行しない(開発サーバーを使い、Dockerfile・Nginx を通らないため。全件は PR の CI が実行)。理由は作業記録に書く。

## 3. 変更ファイル

| ファイル | 変更 |
| --- | --- |
| `apps/web/nginx/default.conf` | 冒頭コメントに Search を足す。`= /` を `/search/` へ。「暫定」のコメントを直す。`/search` 系の location を 3 つ足す |
| `apps/web/Dockerfile` | 冒頭コメント。配信段に `COPY --from=builder /app/dist-search /usr/share/nginx/html/search` と注記(`base: '/search/'`) |
| `apps/web/.dockerignore` | 冒頭コメントの COPY の列挙に `vite.search.config.ts`・`vite.shared.ts`。`dist-search/` を除外に足す |
| `apps/web/README.md` | 「Search の配信はまだしない」等の記述の更新。「`web` コンテナ」の節に配信の確認(手動)の手順を足す |
| `deploy/compose/README.md` | `/` は 302 で `/search/`、`/search` は 301、`/search/` を配信、`dist-search/` もコピー。healthcheck(`/admin/`)は変えない |
| `README.md`(ルート) | 「まだ web から配信していない」を削除。「検索画面を使う」を `http://127.0.0.1:8090/search/` を開く形に。web の役割に Search View。`/admin/` を開く手順・CI の表は変えない |
| `docs/v0.x/system-design/api/api-base-design-v0.9.md` | 同一 v0.9 内の更新。2.2 の `/search/…`・`/` の行、10.4 の BAPI-U-4、9.2.17 の HO-97(対応済み。確認の手段と結果の要約) |
| `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md` | 同一 v0.7 内の更新。「配信は Issue #99 の後」(21・372 行付近)、1.3・3.3・3.5 の現状の記述。過去の記録の文は残す |
| `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.2.md` | 同一 v0.2 内の更新。16 章(差分)に ST-1・ST-2 の実施、確認の手段(v0.1 16 章で未決だった点)と結果、#99 前提の取り消し。v0.1 は変えない |
| 変えないもの | `ci.yml`、`ci_changes.py` と単体テスト、`compose.yaml`、`tests/integration/**`、`apps/web/tests/real-backend/**`、`scripts/**`、SF・UI 仕様、旧版の設計書 |

## 4. フェーズ

調査フェーズは置かない(Admin の実績のある設定と同じ形で、実機の確認で判定できる)。

### フェーズ 1: Nginx・Dockerfile・.dockerignore(メイン)

- ブランチを切り、3 ファイルを変更する。コメントは Admin の書き方に合わせる。
- 確認: `docker build -t loreley-web:delivery-check apps/web` の成功。`docker run --rm --entrypoint nginx loreley-web:delivery-check -t` で構文確認。

### フェーズ 2: 配信の完了条件の確認(メイン。依存: 1)

- `docker run -d --name loreley-delivery-check -p 127.0.0.1:18091:80 …`。起動前に `lsof -i :18091` で空きを確かめる(使用中なら別ポート。既存のコンテナは止めない)。`/api/` は使わない。
- curl で 6 項目と補足を確認
  1. `/` → 302、`Location: /search/`
  2. `/search/` → 200、`Cache-Control: no-cache`、HTML に `/search/assets/…` の参照と `<title>文書を検索 - Loreley</title>`
  3. HTML が参照する JS・CSS が 200 で `immutable`。gzip 要求で `Content-Encoding: gzip`。jpg 5 点が 200 で `image/jpeg`(一覧は `docker exec … ls`)
  4. `/admin/` が 200(Admin の HTML)、`docker inspect` の Health が healthy(開始猶予+間隔を待つ)
  5. `/search/?q=…&source=…&page=2`(URL エンコード)が 200
  6. 256 文字の `source` を 50 件付けた `/search/?…`(約 13 KB)が 414
  - 補足: `/search` → 301 `/search/`。`/search/foo/bar` → 200。`/search/assets/missing.js` → 404 で `Cache-Control` なし。`/index.html` → 404。
- 片付け: 自分が作ったコンテナだけ `docker rm -f`。
- 成果物: コマンドと結果を作業記録に。同じ手順を `apps/web/README.md` に載せる(フェーズ 4)。

### フェーズ 3: Docker 経由の検索・プレビューの確認(メイン。依存: 1)

- `deploy/compose` で `docker compose -p loreley-delivery-check up -d --build`。ポートは `OPENSEARCH_HOST_PORT=19200`・`INDEXER_HOST_PORT=18000`・`WEB_HOST_PORT=18090` ほか空きを確かめた値、`CRAWLER_DOCUMENTS_DIR` は scratch の絶対パス。ユーザーの開発用スタック・Fess には触れない。`up --wait` は使わず `ps` で healthy を待つ。
- データ: scratch に md を数件置き、Admin API(`web` 経由)でデータソースを登録しクロール、ジョブ成功を確認。
- ブラウザ(playwright-cli)で確認: `/` → `/search/` の遷移と未入力の画面(キャラクター)、キーワード検索、データソースでの絞り込み、プレビューの開閉、0 件の顔の画像、再読み込みでの条件復元(クエリ付きの直接表示)、`/admin/` の Dashboard で `web` が normal、コンソールエラー。
- 片付け: `docker compose -p loreley-delivery-check down -v`。scratch のデータは `/bin/rm -rf`。
- 成果物: 結果とスクリーンショットのパスを作業記録に。

### フェーズ 4: 設計書・README の追従(document-writer。依存: 2・3)

- 3 章の文書を更新する。新しい設計判断・ID は作らない。過去の記録の文は書き換えず、冒頭に「同一 vX 内の更新(2026-12-xx。本タスク)」の行を足す。
- 渡すもの: タスク名、`0000`、本プラン、フェーズ 2・3 の作業記録。
- 禁止: 作業記録・`STATUS.md` を書かない。3 章にない文書は変えない。他の古い記述を見つけたら直さず報告する。
- 確認: `cd apps/web && npx prettier --check README.md`(または `npm run format:check`)。

### フェーズ 5: ローカルの回帰確認(メイン。依存: 1・4)

- `cd apps/web && npm run lint && npm run format:check`。`npm run build`・`npm test` はソースを変えていないので省く(理由を作業記録に)。
- ポート 9200/8000/8001/8080/8090 が空いていれば `scripts/run-admin-real-backend-test.sh` と `scripts/run-api-integration-test.sh` を実行。使用中なら止めず、使用元を作業記録に書いて PR の CI で代える(他のプロジェクトの Fess が 9200 を使うことがある)。

## 5. レビュー

- `code-reviewer`(必須): `default.conf`・`Dockerfile`・`.dockerignore`。比較の基準 `250c971`。観点は location の優先順位、キャッシュ・gzip、301・302 の Location、`add_header` の継承、HEALTHCHECK の不変、`.dockerignore` の漏れ。
- `document-reviewer`(必須): 3 章の設計書 3 本と README 3 本。観点は実装・確認結果との整合、同一版内の更新の書き方、過去の記録を書き換えていないこと。
- 上の 2 つは独立なので並列に実行する。
- `test-reviewer`: 省く(テスト・スクリプトを足さないため)。
- `web-ui-reviewer`: 省く(画面のコードを変えず、配信で変わる点はフェーズ 2・3 で確認するため)。
- Critical / Important は修正して再レビュー。Suggestion / Nitpick は対応の要否を判断して作業記録に残す。

## 6. PR と CI

- レビュー後に PR を作る。マージはユーザー。
- CI の実行範囲(README の表と `ci_changes.py` から): `apps/web/**` で `web`・`openapi`・`e2e`(4 シャード)・`e2e-report`・`it (api)`・`admin-real-backend`、`deploy/compose/README.md` で `it` の 3 種すべて・`admin-real-backend`。`python`・`ci-scripts` は実行しない。
- `it (api)`・`admin-real-backend` は新しい Dockerfile で `web` をビルドし、`/admin/` の healthy と EP-13 の `web` の normal を確かめる(既存の CI ジョブへの影響の確認になる)。
- `ci-result` の成功を確認する。失敗したら README の「CI」の手順で調べる。

## 7. タスクレビュー

含める(複数フェーズ・設計書 3 本の状態更新を伴うため)。レビュー完了・作業記録・PR の CI の確認の後に `task-reviewer` に依頼する。Critical / Important は差し戻して再レビュー。

## 8. リスクと対策

- Docker ビルドが遅い・npm レジストリに届かない: 数分かかる。失敗時はネットワークを確かめて再実行。
- ポートの競合(Fess の 9200、開発用スタックの 8090): フェーズ 2・3 は 18091・18090・19200・18000 と別のプロジェクト名。使用中なら別ポート。他のコンテナは止めない。
- 414 が返らない: `large_client_header_buffers` の実効値を `nginx -T` で確かめてから判断。上限は変えない。
- 古いタブの動的 import が再配備で失敗する: `index.html` を `no-cache` にして緩和(Admin と同じ。設計どおり)。
- ロールバック: 3 ファイルの変更を revert すれば `/` は 302 `/admin/` に戻る。設計書は revert の PR で状態の記述を戻す。

## 9. 未解決事項

- 他の文書(SF v0.1、SFE v0.1 など旧版、`search-api-architecture-v0.2.md`)の #99 前提の記述は、本タスクでは触れない(各文書の次の改版で直す。HO-93・HO-97 が正本)。
