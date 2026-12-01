# 0025 フェーズ 10(1/2): 実機環境の用意・実測と、S2「最終更新+更新」の実装

作成: 2026-12-01 / 工程: 実施(フェーズ 10 の前半)。ブランチ `feature/admin-view-phase10`(基準 `28ba72f`。PR #32 マージ後の main)。
本書はフェーズ 10 の前半(環境・実測・S2 の更新ボタン)。最終 UI レビュー・実機通し操作・後始末は 0026 以降。

## 1. 概要

1. 前提の PR #32 はマージ済み(`28ba72f`)。main から feature ブランチを作成。
2. web イメージの `docker build`(FARC-U-26 (1))と、専用 compose 環境の起動、Nginx・タイムアウト・ブラウザ・dev サーバーの実測を行った(2 章)。
3. 0014 4 章 3(ユーザー決定 2026-11-29。フェーズ 10 まで)の **S2 の手動「更新」ボタン+最終更新日時**を、`web-ui-designer`(設計書・モック)→ `code-implementer`(実装・テスト)→ `code-reviewer`・`test-reviewer` で実施した(3 章)。

## 2. 実機確認の結果(これまで)

環境: プロジェクト名 `loreley-adminview`、ホストポート OpenSearch 19200・Indexer 18000・web 18090(すべて 127.0.0.1。事前に空き・同名のコンテナ/ボリューム/ネットワークの不在を確認し、`docker compose config` で展開結果を確認)。`CRAWLER_DOCUMENTS_DIR` はスクラッチパッド(`adminview-docs`: md 6 件・30MB の `oversize.txt`・壊れた `broken.pdf`)。`LORELEY_CRON_TIMEZONE=Asia/Tokyo`、上書きファイル(スクラッチパッド。リポジトリ外)で `LORELEY_API_DASHBOARDS_URL=http://localhost:5601`。起動は opensearch・init → 残りの順(待機がタイムアウトしないよう分けた)。6 サービスすべて healthy。

| 項目 | 結果 |
| --- | --- |
| web イメージの `docker build`(FARC-U-26 (1)) | 成功(1 分 39 秒)。Node 24.22.3 → Nginx 1.30.8 のマルチステージ |
| SPA の直開き・再読込 | `/admin/`・`/admin/sources`・`/jobs`・`/opensearch`・`/sources/new`・`/sources/x/documents`・未知のパスのすべて 200 `text/html`。`/` は 302、`/admin` は 301、`/foo` は 404 |
| `assets/` | 欠落ファイルは 404(`text/html`)。実ファイルは gzip・`Cache-Control: public, max-age=31536000, immutable`。`/admin/` は `no-cache` |
| `/api/admin/v1/…` | 未知のパスは JSON の 404(`not_found`)。`/meta` は `cron_timezone=Asia/Tokyo`・`dashboards_url`(AF-20 の値)を返す |
| **FARC-U-21** `%2F`・`%2E` | **`%2E`(`a%2Eb`・`%2E`)は Nginx 越しでも保持**され、API の `job_not_found`(404)に届く。API を直接呼んでも同じ結果で、Nginx は素通し。`%2F`(`a%2Fb`)は **API(Starlette のルーター)が `/` に復号し**、Nginx 越し・直接とも JSON の 404 `not_found`(「パスが未定義」)になる。実在の `job_id`(`job-<日時>-<16 進>`)に `/` は含まれないため実害なし。`%25 %3F %23` を含む `source_id` は 400 `invalid_request`(`source_id` の `format`)。**所見として申し送り**(`job_id` に `/` を許す設計にするなら API 側の対応が要る) |
| 413 | 3MB の本文の POST は Nginx の HTML の 413(`client_max_body_size 2m`) |
| **FARC-U-16** タイムアウト | 書き込み: `crawler` を `docker pause` して `POST …/crawl-jobs` → **60.0 秒で JSON の 504 `crawler_response_lost`(`outcome_unknown: true`)**。クライアントの仮値 90 秒・Nginx `proxy_read_timeout 90s` より前に返り、HTML の 504 にならない。このとき実際にはジョブが作られた(J1 に 2 件目が出た)ので、「結果不明」が現実に起きる経路。読み取り: `opensearch` を `docker pause` して `GET /sources`・`/jobs`・`/sources/{id}` → **約 10 秒で 503 `unavailable`**(`retryable: true`)、`/dashboard` は 200(約 3 秒で部品ごとに判定)。クライアントの仮値 45 秒より十分短く、**仮値のままで整合**。複数読み取りを順に行う EP の最悪値までは測っていない(EP-01・02・10 の通常時は一括) |
| **FARC-U-15** Firefox・WebKit | Playwright の Firefox **159.0**・WebKit **27.2**(指定の Firefox 128・Safari 16.4 は入手できず**未確認**)で、D1・S1・J1・O1・S2 が開き、`:has()`・`color-mix()`・コンテナクエリ・`dvh` が対応、コンソールエラー 0・外部要求 0・横スクロールなし、再読込で SPA が返る。DLG-1 は、Chromium・Firefox ともフォーカスが開いたとき見出しへ移り、Tab は内側で循環し、Esc で閉じ、フォーカスがトリガーへ戻る。WebKit は macOS の既定で Tab が `button` に止まらないため循環は body とチェックボックスの往復になる(プラットフォームの挙動)。マウスのクリックで開いた場合は Safari がボタンにフォーカスを与えないため、閉じたときのフォーカスは `main` に戻る(キーボードの Enter で開けばトリガーへ戻る)。ブラウザは `npx playwright install firefox webkit`(`~/Library/Caches/ms-playwright`) |
| dev サーバー(`LORELEY_DEV_API_TARGET`) | `LORELEY_DEV_API_TARGET=http://127.0.0.1:18090 npm run dev -- --port 5173` で `/admin/` 200、`/api/admin/v1/meta`・`/sources` が実 API の応答。待ち受けは `localhost` のみで `127.0.0.1` では接続不可(Vite 既定。設計どおり)。`/admin`(スラッシュなし)は 404(設計どおり)。確認後に停止 |
| FARC-U-24 の入口 | 失敗ジョブ(`enumeration_failed`。存在しない `root` を登録しクロール)を 1 件作成(DLG-4 の確認用)。`stalled=true` は未作成(最終 UI レビューで試す) |

## 3. S2「最終更新+更新」の実装(0014 4 章 3)

- **設計書**(`web-ui-designer`): `docs/v0.x/ui-design/admin/sources-v0.1.md`(#33 を「置く」に変更。元の案と経緯は履歴に残した。1.1〜1.3・1.8〜1.10・5 章)、`admin-view-v0.1.md`・`design-system-v0.1.md`(注記)、モック `admin-sources-detail-v0.1.html`(6 状態)。置き場所は**案 A「ページ見出しの右の操作ボタン群の先頭」**(J2・D1・O1 と同じ型)。代替 B(独立ツールバー行)・C(説明行)・D(設定値カード見出し)は不採用(5 章に理由)。
- **実装**(`code-implementer`): `SourceRefreshControl.vue`(新規)、`PageActions`・`PageHeader`・`DetailPage` に `lead`・`actions-lead` スロット、`useSourceDetailPage` に `refresh`・`refreshView`・`refreshAnnouncement`。Vitest +17(2838 件)、E2E 15 件追加(`sources.spec.ts`)。
- **設計書との差異・判断**: 「更新」は設計書 1.2 のとおり既定サイズ 36px(S1・O1 は small のまま)。600px 未満で最終更新+更新の群を `flex-basis:100%`(設計書 1.10 の「375px で 2 行」を満たすため)。通知(`role="status"`「データソース詳細を更新しました」)は更新押下で始まった取得の成功時のみ(S2 だけの追加。不要なら 1 行削れる)。
- **レビュー**: `code-reviewer`: Critical・Important なし(Suggestion 1: 連続失敗時は無通知 → **許容**(アラートは既に常時表示。MVP)。Nitpick 2 → コメントを足して対応)。`test-reviewer`: Critical なし・Important 2(E2E の「フォーカス復帰で再取得しない」が `document` で bubbles なしのイベントのため変異を検出できない / 単体の二重押下が同期連続呼び出しで `cancelRefetch: true` を検出できない)→ **対応済み**(`window` へ発火+通信 1 往復後に数える / 1 回目の後に `flushPromises`。メインエージェントが `cancelRefetch: true` と `refetchOnWindowFocus: true` の変異で失敗することを確認し復元)。Suggestion 2(`sourceId` 切替時の通知抑止の単体・stale 時の単体でのボタン状態)と Nitpick(テスト題名の修正は対応・固定 1500ms 遅延)は**見送り**(E2E が補う・実害小)。変異 16 件中、残りはすべて検出。再レビューは省略(修正はテストのみで小さく、変異で確認したため)。
- **検証(メインエージェントが再実行)**: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build`(JS 828.39 kB・gzip 266.86 kB。FMOD-U-11 の 826.70 から +1.7 kB)・`test` 2838 件成功。E2E は実装者が 5 ファイル 387 件成功(全件は 15 分超のため未実行。最終の全件実行はフェーズ 10 の最後)。

## 4. システム設計の追従箇所(フェーズ 11 の申し送りへ。触っていない)

`ui-admin-frontend-architecture-v0.2.md` の 507・508・534・1040 行(S2 の更新手段・#33・FARC-P-31)、`ui-admin-frontend-module-structure-v0.2.md` の 476・479・550 行(`SourceDetailPage`・`useSourceDetailPage`・画面表・testid)、`admin-api-v0.1.md` の 88・93 行付近(任意)。`ui-admin-functions-v0.1.md` は不要。

## 5. 未対応・次にやること(フェーズ 10 の残り)

- 置き場所(案 A)・文言・`role="status"` の追加は**案**。ユーザーの承認は未取得(最終 UI レビューの結果とあわせて確認する)。
- 実 API での通し操作・最終 `web-ui-reviewer`・FARC-U-23・24・26 (2)(3)・AF-20・後始末(compose の停止・イメージ・テスト文書の削除。**Playwright の Firefox・WebKit はキャッシュに残す**か削除するかを後始末で判断)。
- 残った作業: X1 の注記ブロックの読み込み中の扱い・`tabpanel` の `tabindex`(0018 6 章)と、S2・J2 の 404 経路のキャッシュ(0022 5 章)は、最終 UI レビューの結果を見て判断。
