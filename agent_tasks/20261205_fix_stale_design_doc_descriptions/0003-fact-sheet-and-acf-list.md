# 0003 フェーズ 0: 事実シートと A・C・F の箇所一覧

作成: 2026-12-05 / 工程: 実施(フェーズ 0)。ブランチ `docs/issue-54-fix-stale-design-docs`、基準 main = `ddefe3e3ccca8592f85ff79225bec5e4d19ad3b6`。D の一覧は 0004。
作成方法: 調査エージェント(読み取り専用)の報告を、メインエージェントが整理して保存した。抜き取り検証(メインエージェント): `apps/api` の `WEB_DIST`・`static_web`・`web_dist`・`WebDistProbe` が 0 件、`server/` は `app.py` のみ、`probes/` に `web_dist.py` なし、`check(url)` の署名、`create_admin_router` が個別サービスを受ける形、`ClientDisconnect` の実装(`common/http/body.py:56`)、D の「admin 実装時」67 行。
扱いの記号: i=実装済み→現在形 / ii=作らなかった→「作らない」か削除 / iii=確認事項→状態を保ち時制だけ / iv=当時の記録→変えない / v=#39 の範囲 / vi=範囲外のずれ→記録だけ / 現状=変更不要。

## 1. 事実シート(FX)

| ID | 事実 | 根拠 |
| --- | --- | --- |
| FX-01 | web(Nginx): `/`→404、`= /`→302 `/admin/`(Search View までの暫定)、`= /admin`→301 `/admin/`。`absolute_redirect off` | `apps/web/nginx/default.conf:22-24,27-29,31-33,13` |
| FX-02 | `/admin/` は `try_files $uri /admin/index.html` と `Cache-Control: no-cache`。assets/ 以外の欠落ファイルも index.html(200)になる(許容) | `default.conf:39-42,35-38` |
| FX-03 | `/admin/assets/` は `try_files $uri =404`、`public, max-age=31536000, immutable`、gzip(欠落は 404) | `default.conf:48-56,44-47` |
| FX-04 | `/api/` プロキシ: `resolver 127.0.0.11 valid=10s`、`set $api_upstream http://api:8080`、connect 5s / send 30s / read 90s、`client_max_body_size 2m` | `default.conf:59-87,17` |
| FX-05 | web イメージ: Node 24.22.3 でビルド → nginx 1.30.8-alpine。dist を `/usr/share/nginx/html/admin` へ。`HEALTHCHECK` は `wget http://127.0.0.1/admin/` | `apps/web/Dockerfile:18-19,30,9,47,49,54,62-63` |
| FX-06 | compose の `api`: `ports` なし。`LORELEY_API_WEB_URL: http://web:80`。`depends_on` は opensearch・opensearch-init のみ(crawler・indexer・web は待たない) | `deploy/compose/compose.yaml:220-250(228,240-246),30-33` |
| FX-07 | compose の `web`: `build: ../../apps/web`、`ports: 127.0.0.1:${WEB_HOST_PORT:-8090}:80`、`depends_on: api`(`service_healthy`) | `compose.yaml:252-265`、`deploy/compose/.env.example:14` |
| FX-08 | `web_url`: 必須(既定なし)。scheme は `http` のみ、パスは空か `/` のみ・クエリ不可、戻り値は末尾 `/` なし。`crawler_url`・`indexer_url` と同じ検証器 | `apps/api/src/loreley_api/config.py:104,132-139,240`、`tests/test_config.py:28,91,222` |
| FX-09 | `AdminSettings.web_url` | `admin/settings.py:12-13`、`admin/dependencies.py:136` |
| FX-10 | EP-13 の `web`: 確認先 `{web_url}/admin/`(`WEB_HEALTH_PATH="/admin/"`)。`crawler`・`indexer`・`opensearch`・任意コンポーネントと同じ **`probe` の枠で並行確認**。枠を通さない例外はない | `admin/services/dashboard.py:33-35,74,104-113,84-86,70` |
| FX-11 | HTTP 確認: `GET`、`redirect=False`(3xx は `unexpected_status`)、`retries=False`、本文を読まない。判定は **2xx で normal**(200 に限らない)。接続拒否・名前解決失敗は abnormal、タイムアウトは undetermined | `infrastructure/probes/http_probe.py:48-56`、`classification.py:18-29` |
| FX-12 | `probe` 区分の同時実行上限 8 | `common/concurrency.py:26,33` |
| FX-13 | **不在**: `server/` は `app.py`・`__init__.py` のみ。`probes/` は `__init__`・`classification`・`config`・`http_probe`・`ports` のみ。`WEB_DIST`・`WebDistProbe`・`web_dist`・`static_web`・`app.frontend`・`StaticFiles`・`/app/web` は apps/api の src・tests・README で 0 件(apps・deploy・scripts・tests・infra・.github も 0 件)。※追跡外・gitignore 済みの古い pyc が 1 つ(`probes/__pycache__/web_dist.cpython-312.pyc`)。ソースではないので無視 | `ls`・`grep -rn`・`git ls-files` |
| FX-14 | api イメージは Web を含まない | `apps/api/Dockerfile:10,47-52,66-67` |
| FX-15 | README が現状を記述済み(「Web UI の配信は api の役割ではない」「WEB_URL 必須・`{WEB_URL}/admin/` の 200 で normal」「api は ports なし」) | `apps/api/README.md:14,58,100,113,157`、`deploy/compose/README.md:21-22,53,121,127,140-141` |
| FX-16 | `fastapi>=0.143.2,<1`(値は不変) | `apps/api/pyproject.toml:8` |
| FX-17 | サブアプリ: `servers=[{"url": ADMIN_API_PREFIX}]` 固定+`root_path_in_servers=False`。`FastAPI(root_path=…)` は api のどこにも使っていない | `admin/app.py:164-168`、`main.py:131-137`、`common/http/middleware.py:12,51-52,86-100` |
| FX-18 | `no-store` は `/api/` の応答だけ | `common/http/middleware.py:6,38,54-57` |
| FX-19 | dev プロキシ: 既定 `http://127.0.0.1:8090`、`LORELEY_DEV_API_TARGET` で上書き | `apps/web/vite.config.ts:7-11,27-31`、`apps/web/README.md:183` |
| FX-20 | コードに残る古い説明: `ComponentId` の docstring「`web` は…`api` が配信する Web UI の表示名」。OpenAPI の description・生成物にも出る。コード側が「OpenAPI を変えないため直していない」と明記。**範囲外のずれ(vi)。HO-55・HO-60 が扱うとしている** | `admin/base/codes.py:71,74-76`、`apps/web/openapi/admin-v1.json:117` |
| FX-21 | 結合テストの上書き: api を `127.0.0.1:${API_HOST_PORT:-8080}:8080` で publish、web は実物を使い `/app/web` mount と `fixtures/web` は無い。`test_01_startup` が `web=normal` を確認。※HO-56 の根拠は apps 配下ではなくリポジトリ直下の `tests/` | `tests/integration/api/compose.test.yaml:58-75`、`test_01_startup.py:57-78` |
| FX-22 | D 4.12(c) の実装状況: `ClientDisconnect` は捕捉済み(WARNING 1 行+400 `invalid_request`)。`Depends` の関数の `async def` 検査は実装済み | `common/http/body.py:7,16,56`、`tests/common/http/test_body.py:180`、`tests/architecture/test_http_rules.py:172,307` |

## 2. A・C・F の grep 件数(7 章の語。行数)

| 語 | A | C | F |
| --- | --- | --- | --- |
| `admin 実装時` | 7 | 0 | 0 |
| `未実装` | 4 | 0 | 1 |
| `WEB_DIST_DIR` | 10 | 7 | 2 |
| `web_dist` / `static_web` / `app.frontend` | 2 / 1 / 10 | 0 / 0 / 0 | 0 / 0 / 0 |
| `静的配信` | 10 | 2 | 4 |
| `/app/web` | 9 | 4 | 0 |
| `BAPI-U-1` | 5 | 0 | 1 |
| `HO-1〜HO-5` | 4 | 2 | 0 |
| 語に当たった行の和集合(index.html・publish・作成済みを含む) | 51 | 15 | 11 |

一覧の行数: A=69(ヒット 51+語に当たらない 18)、C=31(15+16)、F=18。ヒット行はすべて下表に入っている。

## 3. A(api-base-design v0.4 → v0.5)の箇所一覧

| ID | 行 | 該当 | 節 | 扱い | 直し方 | 根拠 |
| --- | --- | --- | --- | --- | --- | --- |
| A-01 | 3 | 版行 | 冒頭 | iv | 新しい版の行を前に足し、旧記述は「以下は v0.4 の記述」で残す | — |
| A-02 | 28 | v0.2 履歴「v0.1 の…静的配信の担当。HO-59・65は本改訂では直さない」 | 履歴 | iv | 変えない | — |
| A-03 | 34 | v0.1 履歴(WEB_DIST_DIR など) | 履歴 | iv | 変えない | — |
| A-04 | 59 | B v0.5 | 関連表 | 現状 | 変更なし | — |
| A-05 | 60 | C v0.4・D v0.2 | 関連表 | i | C v0.5・D v0.3 | P-8 |
| A-06 | 61 | E v0.5・F v0.5 | 関連表 | i | F v0.6 | P-8 |
| A-07 | 73 | 「Admin API と Web UI の静的配信だけ」 | 1 章 | i | 「Admin API だけ。Web UI の配信は `web`(Nginx)」 | FX-01〜05,13 |
| A-08 | 83 | 図 `/admin/… Web UI(静的配信)` | 2.1 | i | `web`(Nginx)が配信し api は配信しない図に。`web` の `/api/` プロキシも示す | FX-01〜04 |
| A-09 | 90 | 図 `api ─GET /healthz→ crawler・indexer` | 2.1 | i(追加) | `api ─GET /admin/(2xx)→ web` を足す | FX-10,11 |
| A-10 | 93 | BAPI-K-2「`web` は独立コンテナではなく、api が静的ファイルを配信」 | 2.1 | i | 「`web` コンテナ(Nginx)が配信し `/api/` を api へプロキシ。同一オリジン・CORS 不要は維持」 | FX-05,13 |
| A-11 | 101 | `/admin/…` の行(`app.frontend` 前提、SPA フォールバック、「静的ファイルの欠落は返さない」) | 2.2 BAPI-P-2 | i | Nginx の `try_files`。assets/ の欠落は 404、assets 以外の欠落は 200 の index.html(許容)、`/admin`→301、`/`→302。**現文「欠落は返さない」は実装と食い違うので訂正する**(設計変更ではなく実装・E 3.3 に合わせる訂正。P-1) | FX-01〜03 |
| A-12 | 104 | 「上記以外 JSON の 404。`/` と Search View の配置は未決(BAPI-U-4)」 | 2.2 | iii | 未決は保つ。現状(`/`→302 `/admin/` は暫定、定義外は Nginx の 404)を注記 | FX-01 |
| A-13 | 106 | フォールバックの範囲の解釈(ゲート2) | 2.2 | iii | 解釈は保ち、assets/ 以外の欠落は 200 index.html を許容している旨を注記 | FX-02,03 |
| A-14 | 107 | 「`app.frontend()` を第一候補…細部は実装時に確認(BAPI-U-1)」 | 2.2 | ii | 「`app.frontend()` は使わない(Nginx の `try_files`。G4-1)」。BAPI-U-1 は消滅(後継 HO-58) | FX-02,13 |
| A-15 | 114 | 「api のホストへの publish は 127.0.0.1 に限る」 | 2.3 BAPI-P-14 | i | 「api は publish しない。`web` だけ `127.0.0.1:${WEB_HOST_PORT:-8090}:80`」 | FX-06,07 |
| A-16 | 135 | fastapi `>=0.143.2`(`app.frontend()` を含むため) | 3 BAPI-P-8 | iii | 値は変えず、理由に「当初の理由。配信が `web` に移った後も値は変えていない」 | FX-16 |
| A-17 | 140 | 「本書は、api がビルド成果物を静的に配信することだけを定める」 | 3 | i | 「配信は `web` が担う(E)。本書は定めない」 | FX-05 |
| A-18 | 146 | `CRAWLER_URL`・`INDEXER_URL` は http 限定 | 4 BAPI-P-24 | i(追加) | `WEB_URL` も http 限定と追記(C 7.3 と同じ) | FX-08 |
| A-19 | 160 | `WEB_DIST_DIR` の行(既定 `/app/web`。G3-16) | 4 | ii→i | 行を削除し `WEB_URL` の行を足す(必須・http のみ・パス無し・確認先 `{WEB_URL}/admin/`・compose は `http://web:80`) | FX-08,10,13 |
| A-20 | 171 | 「静的アセット(/admin/…)には付けない(ハッシュ付きはキャッシュしてよい)」 | 5.1 | i | `no-store` は `/api/` だけ。静的アセットは Nginx 側(`/admin/`=no-cache、assets=長期)と明記 | FX-02,03,18 |
| A-21 | 221 | 「サブアプリへの `FastAPI(root_path=…)`・入れ子・`servers`・`paths` は未検証で、admin 実装時に確認(BAPI-U-2)」 | 5.4 | iii | `servers`・`paths` は確認済み(固定・相対)。入れ子と `FastAPI(root_path=…)` は未検証のまま「実装時確認」(P-7) | FX-17 |
| A-22 | 279 | 「ビルドは `apps/api`(Web UI のビルド成果物を含むマルチステージ…)」 | 8 | i | api イメージは Web を含まない。Web は `apps/web/Dockerfile`(HO-37 の読み替え) | FX-05,14 |
| A-23 | 280 | 「ホストへの publish は 127.0.0.1 に限る(`127.0.0.1:${API_HOST_PORT:-8080}:8080`)」 | 8 BAPI-P-14・P-19 | i | api は `ports` なし。`web` だけ `127.0.0.1:${WEB_HOST_PORT:-8090}:80`。`API_HOST_PORT` は結合テストの上書きのみ | FX-06,07,21 |
| A-24 | 281 | 環境変数の列挙 | 8 | i(追加) | `LORELEY_API_WEB_URL`(`http://web:80`)を足す | FX-06 |
| A-25 | 282 | `depends_on`:「crawler・indexer は待たない」 | 8 | i(追加) | 「crawler・indexer・web は待たない」 | FX-06 |
| A-26 | 292 | 9.1「実施を確認できたものだけ『対応済み』(HO-51 と HO-34・35・40・41・43〜45)」 | 9.1 | i | HO-53〜57・59・65 を足す(P-6) | P-6 |
| A-27 | 293 | 「SD への申し送り(HO-1〜HO-5)」 | 9.1 | 現状 | SD の HO 範囲の意味で正しい | — |
| A-28 | 296 | 「他の HO-1〜HO-50 は設計タスクが出した」 | 9.1 | 現状 | 当時の区切りとして正しい | — |
| A-29 | 297 | 「…追従改訂は HO(HO-59・60・65)で申し送る」 | 9.1 | iv | v0.2 の記述。変えない | — |
| A-30 | 303 | 状態の付け方 | 9.1 | i | v0.5 の「対応済み」の付け方を 1 文足す | — |
| A-31 | 313 | HO-2 状態「未対応(内容を変更)」 | 9.2.1 | 現状 | 変えない(P-6) | — |
| A-32 | 375 | HO-34 状態「ports はゲート4で外すことになった(HO-54)」 | 9.2.7 | 記録のみ | 実装済みだが P-6 の更新対象外。**変えない**。作業記録に「状態が実装に追従していない」と残す | FX-06 |
| A-33 | 377 | HO-36 状態「未対応(読み替え)」 | 9.2.7 | 記録のみ | 同上(実装済み。FX-05) | FX-05 |
| A-34 | 378 | HO-37 同上 | 9.2.7 | 記録のみ | 同上(FX-07) | FX-07 |
| A-35 | 386 | HO-40「`web` への適用が残る(README の更新は前提タスク B+C)」 | 9.2.8 | 記録のみ | 同上(README 反映済み。FX-15) | FX-15 |
| A-36 | 387 | HO-41 同上 | 9.2.8 | 記録のみ | 同上 | FX-15 |
| A-37 | 403 | HO-47「`app.frontend("/admin")` の細部(FARC-U-6…)」 | 9.2.10 | iv | 変えない | — |
| A-38 | 404 | HO-48「BAPI-U-1 は消滅。BAPI-U-2 は部分解消」 | 9.2.10 | 現状 | P-7 と整合。変えない | — |
| A-39 | 416 | HO-51 内訳「`Depends` の `async def` 検査は未実装」 | 9.2.10 | iv | 変えない(当時の記録。実際は実装済み。FX-22) | FX-22 |
| A-40 | 423 | 「実装上の注意(admin 実装時)」 | 9.2.10 | iv | 変えない | — |
| A-41 | 428 | HO-51 内訳「`ClientDisconnect`…admin 実装時に別扱いを検討」 | 9.2.10 | iv | 変えない(実際は対応済み。FX-22) | FX-22 |
| A-42 | 431 | HO-51 内訳「基盤が未実装のもの…`/admin/` の静的配信と WEB_DIST_DIR」 | 9.2.10 | iv | 変えない | — |
| A-43 | 432 | 「B・D・C の『HO-1〜HO-50』…を更新した」 | 9.2.10 | iv | 変えない | — |
| A-44 | 436 | 9.2.11 冒頭「状態はすべて『未対応』(HO-58 だけ『実装時確認』)」 | 9.2.11 | i | 「v0.5 で HO-53〜57・59・65 は対応済み」の注を足す | — |
| A-45 | 441 | HO-53「未対応」 | 9.2.11 | i | 対応済み(確認日・根拠 FX-01〜05,07) | FX-01〜05,07 |
| A-46 | 442 | HO-54 | 9.2.11 | i | 対応済み(FX-06,07,15,21) | FX-06,07,15 |
| A-47 | 443 | HO-55 | 9.2.11 | i | 対応済み(FX-08〜13)。ただし `ComponentId` の説明文は未更新(FX-20)なので、状態欄に「説明文は HO-60 で」と添える | FX-08〜13,20 |
| A-48 | 444 | HO-56 | 9.2.11 | i | 対応済み(FX-21。リポジトリ直下 `tests/integration/api/…`) | FX-21 |
| A-49 | 445 | HO-57 | 9.2.11 | i | 対応済み(FX-19) | FX-19 |
| A-50 | 447 | HO-59 | 9.2.11 | i | 対応済み(#54。A v0.5) | — |
| A-51 | 448 | HO-60(B) | 9.2.11 | v | 変えない(#39) | — |
| A-52 | 453 | HO-65 | 9.2.11 | i | 対応済み(#54。C v0.5・D v0.3) | — |
| A-53 | 480 | HO-71 (7)「B 8.1・C 6.3 は WEB_DIST_DIR のまま…Issue #39」 | 9.2.14 | i | 状態欄に「C 6.3 は #54 で解消(C v0.5)。B 8.1 は #39」 | P-6 |
| A-54 | 503 | G3-16(`WEB_DIST_DIR` の既定 `/app/web`) | 9.3 | iv | 回答の列は変えず、関連列に「HO-59(v0.5 で撤去。G4-1)」 | P-3 |
| A-55〜59 | 514,519,526,530,532 | G4 の記録(G4-2 など) | 9.4 | iv | 変えない | — |
| A-60 | 550 | 「`apps/api/`・`apps/web/` は存在しない(新規)」 | 10.1 | iv | 変えない(日付つき確認記録) | — |
| A-61 | 551 | 「技術事実(`app.frontend()`…)は 0004 による」 | 10.1 | iv(+注) | 変えない。「`app.frontend()` は使わない(HO-59)」の注のみ | FX-13 |
| A-62 | 553 | 「確認していないこと: `app.frontend("/admin", …)` の細部(BAPI-U-1)、…BAPI-U-2」 | 10.1 | iii | BAPI-U-1 は消滅、BAPI-U-2 は確認済みの範囲と未検証の範囲の注 | FX-17 |
| A-63 | 562 | BAPI-K-2「Web UI は api が静的配信する」 | 10.2 | i | 内容を「`web`(Nginx)が配信」、出典を確定(ユーザー指示 2026-11-26。0003) | P-1 |
| A-64 | 577 | BAPI-P-2(`app.frontend()` を第一候補) | 10.3 | i | 内容を Nginx の `try_files` に。区分は承認済みの案(ゲート4。G4-1) | FX-02 |
| A-65 | 583 | BAPI-P-8 | 10.3 | iii | 値は変えず理由の注(A-16) | FX-16 |
| A-66,67 | 589,594 | BAPI-P-14・P-19(publish は 127.0.0.1) | 10.3 | i | G4-2 に合わせる(A-15) | FX-06,07 |
| A-68 | 620 | BAPI-U-1 | 10.4 | ii | 「消滅(後継 HO-58)」 | FX-13 |
| A-69 | 621 | BAPI-U-2(`servers`・`paths`…。決める場所=admin 実装時) | 10.4 | iii | 内容欄を「入れ子のマウント・サブアプリの `FastAPI(root_path=…)`」だけに。決める場所は「実装時確認(入れ子・`root_path` を使うとき)」。状態は未決(P-7) | FX-17 |

## 4. C(admin-api-architecture v0.4 → v0.5)の箇所一覧

| ID | 行 | 該当 | 節 | 扱い | 直し方 |
| --- | --- | --- | --- | --- | --- |
| C-01 | 7 | 「A 9章(HO-1〜HO-51)」 | 冒頭 | i | 「HO-1〜HO-71」(P-9) |
| C-02 | 29 | v0.1 履歴(HO-1〜HO-51 に統一、WEB_DIST_DIR を含む) | 履歴 | iv | 変えない |
| C-03,05,06 | 45,47,48 | A v0.4・D v0.2・F v0.5 | 関連表 | i | A v0.5・D v0.3・F v0.6(P-8)。B v0.5(L46)は現状 |
| C-07 | 77 | 図「Admin View(ブラウザ)─HTTP(同一オリジン)→ api コンテナ」 | 2.1 | i | ブラウザ→`web`(Nginx `/api/`)→api の経路 |
| C-08 | 82 | 図の④「環境変数・WEB_DIST_DIR」と③の確認先 | 2.1 | i/ii | ④は「環境変数」のみ、③に `web`(`GET /admin/`)を足す |
| C-09 | 681 | 「Indexer・Crawler は `GET {URL}/healthz`」 | 6.1 | i(追加) | `web` は `GET {WEB_URL}/admin/` と一文足す |
| C-10 | 684 | 「`crawler`・`indexer`・`opensearch`・任意コンポーネントの確認は…並行」 | 6.1 | i | `web` を並行確認の対象に加える |
| C-11 | 686 | 「確認の実行はプローブ専用の枠(8.1。上限 8)」 | 6.1 | 現状 | 変更不要 |
| C-12 | 692 | 6.2 の対象 | 6.2 | i(追加) | `web` を足す |
| C-13 | 717 | 「`crawler`・`indexer` は http 限定で起きない」 | 6.2 | i(追加) | `web` も http 限定 |
| C-14 | 724 | `web` の判定(`WEB_DIST_DIR` の index.html を stat、枠を使わない例外。AAA-P-28) | 6.3 | i/ii | `{WEB_URL}/admin/` を `crawler` と同じ HTTP 確認(**2xx で normal**、3xx 非追従)。枠の例外の文は削除し AAA-P-28 に訂正の注 |
| C-15 | 729 | 6.4「確認先はすべて環境変数(`CRAWLER_URL`・…)」 | 6.4 | i(追加) | `WEB_URL` を列挙に足し、http 限定の括弧に含める |
| C-16 | 756 | `INDEXER_URL` の行 | 7.2 | i(追加) | 直後に `WEB_URL` の行(URL・必須・7.3・http のみ・確認先 `{WEB_URL}/admin/`。区分=実装で確定。名前は HO-55 で決めた) |
| C-17 | 766 | `WEB_DIST_DIR` の行(既定 `/app/web`。AAA-P-43) | 7.2 | ii | 行を削除(AAA-P-43 は廃止の注) |
| C-18 | 772 | 7.3「`CRAWLER_URL`・`INDEXER_URL` は…http だけ」 | 7.3 | i(追加) | `WEB_URL` も同じ検証と足す |
| C-19 | 794 | 8.1 表「probe / EP-13 の確認 / 8」 | 8.1 | 現状 | 変更不要 |
| C-20 | 870 | 10 章「静的配信・URL・公開範囲: A 2.1〜2.3」 | 10 | i | 配信は `web`(A 2.1)、publish は `web` だけ |
| C-21 | 871 | 10 章 (4)「Dockerfile が dist/ を `LORELEY_API_WEB_DIST_DIR` の既定 `/app/web` にコピー」。(2)「現在の compose はこれらの変数をまだ揃えておらず…(I-93)」 | 10 | ii/iii | (4)は「`LORELEY_API_WEB_URL` を渡す。dist のコピーは web の Dockerfile(A 8)」。(2)は「揃えた(HO-35 対応済み)」 |
| C-22 | 891 | 11 章 #10「`web`(`index.html` の有無)」 | 11 | i | `web` の HTTP 確認(2xx=normal、3xx は unexpected_status、接続拒否・名前解決失敗) |
| C-23 | 894 | 11 章 #13「URL の検証…https で失敗」 | 11 | i(追加) | `WEB_URL` を足す |
| C-24 | 911 | 「`apps/api/`・`apps/web/` は存在しない(新規)」 | 12.1 | iv | 変えない |
| C-25 | 930 | AAA-K-8「Web UI は api が同一オリジンで静的配信する」 | 12.2 | i | 内容を「`web`(Nginx)が配信」、区分を確定(ユーザー指示 2026-11-26。0003)(P-1) |
| C-26 | 965 | AAA-P-28「`web` の確認を枠に渡さない…(ゲート3)」 | 12.3 | i | 訂正の注(G4-4 と実装)。区分は承認済みのまま |
| C-27 | 978 | AAA-P-41 | 12.3 | i(追加) | `WEB_URL` も実装で http 限定(実装で確定) |
| C-28 | 980 | AAA-P-43「`WEB_DIST_DIR` の既定 `/app/web`」 | 12.3 | ii | 「廃止(v0.5。web が配信、`WEB_DIST_DIR` は作らない)」。ID は残す(P-2) |
| C-29,30 | 1035,1036 | 12.6 の行(AAA-P-40・41、AAA-P-43) | 12.6 | iv(+注) | ゲート3の記録。変えず「(v0.5 で廃止)」の注のみ |
| C-31 | 1070 | 12.7「6 | `web` の確認、任意コンポーネントの `not_configured` | 6.3」 | 12.7 | 現状 | 割り当てはそのまま正しい |

メモ: 0002 3 章の「L986」は AAA-P-49(`web` に到達できる人)で 6.3 とは無関係。6.3 を参照するのは L965 と L1070。C に `WEB_URL` は 0 件で、6.2・6.4・7.2・7.3・11 章 #13・AAA-P-41 にも追記しないと C 内で矛盾する(plan 3 章の列挙に加える)。

## 5. F(module-structure v0.5 → v0.6)

直すのは **F-01(L350)と冒頭だけ**(P-10)。

| ID | 行 | 扱い | 内容 |
| --- | --- | --- | --- |
| F-01 | 350 | **i(直す)** | `withKey.ts` の行。3 列(ファイル/内容/EP)の表で、行のエスケープされていない `\|` が 4 個。末尾の `\|` がないため「依存が重くなったときの代替(SDK 関数から独自の Options を組み立てる)は E の FARC-U-22 の (6)。」が 4 つ目のセルになり、GFM では描画されない。この文を「内容」セルの末尾(`…(R4)。` の後)に移し、3 セル(エスケープなし `\|` 4 個)にする。表全体の走査で列数の不一致はこの 1 行だけ(A・C は 0) |
| F-02〜F-17 | 52,64,102,136,140,142,234,196,804,812,839,313,326,334,515,619,859,862,864,875,960,1000,1001,1005-1020 | v(#39)/iv/現状 | 前提タスク B+C の将来形の記述(F の 313 行・1000 行を含む。HO-71)は #39 のフェーズ 3。L619(assets 以外の未知パスは index.html 200)は FX-02 と一致=現状。L859・862・864・960 は当時の記録。L1015 は実装と食い違う(`WEB_DIST_DIR/index.html` の有無で判定)が #39 で書き直す |
| F-18 | 53,232,385,388,541,829,856,1012 | 現状 | `\|` を含む行。正しいエスケープで崩れていない(plan の 6 行に 541・856 が加わる。どれも変えない) |

## 6. A 9 章の HO

| HO | 対象 | 現状の状態 | v0.5 での扱い |
| --- | --- | --- | --- |
| HO-2 | SD §7.2 | 未対応(内容を変更) | 変えない |
| HO-52 | 前提タスク A | 未対応 | 変えない |
| HO-53〜57 | 前提タスク B+C | 未対応 | **対応済み**に更新(根拠は下) |
| HO-58 | Nginx の実装時確認 | 実装時確認 | 変えない(`%2F`・`%2E` の実機確認などは今回確認していない) |
| HO-59 | A 本文 | 未対応 | **対応済み(#54。A v0.5)** |
| HO-60 | B | 未対応 | 変えない(#39) |
| HO-65 | C・D | 未対応 | **対応済み(#54。C v0.5・D v0.3)** |
| HO-66・70 | 画面仕様・C・D・E・F ほか | 未対応/一部対応 | 変えない(#39) |
| HO-71 | 複数 | 一部対応 | (7) に「C 6.3 は #54 で解消(C v0.5)。B 8.1 は #39」を追記 |
| HO-34・36・37・40・41 | — | 実装済みだが状態が古い | **変えない**(P-6 の更新範囲外)。A-32〜A-36 に記録。別 Issue の候補 |

HO-53〜57 の根拠: HO-53=FX-01〜05,07(HO-53 本文と全項目一致)/HO-54=FX-06,07,15,21(`compose.yaml:246` に api の ports なし、`:254-257`)/HO-55=FX-08〜13(撤去も確認。`ComponentId` の説明文のみ未更新=FX-20 なので状態欄に「説明文は HO-60 で」)/HO-56=FX-21/HO-57=FX-19。

**D の「本書に関わる HO」(P-9)の決め直し**: 現状 HO-39・48・49・51。追加: **HO-65**(対応済み。#54)・**HO-70**(未対応・#39)・**HO-71**(D は改訂しない)。HO-69(D の AAM-P-30・31 は D v0.2 で反映済み)は「参考」として併記してよい。HO-72 以降は #39 が足す。

## 7. 範囲外のヒット(P-10。記録のみ)

| 文書 | 分類 | 内容 |
| --- | --- | --- |
| B(admin-api-v0.5) | v(#39。HO-60) | L1068・1082(8.1 の `web` は `WEB_DIST_DIR/index.html`)、L1283・1308・1343(10.1・10.2・AAPI-P-8)、L1413(I-72)、L1472・1479(#10・#17)、L1543・1546(11.9)。B L88・L93(0030 C-4)は陳腐化(B v0.5 の 1.3 に S2 の「手動更新のみ」はなく、X1 の行は実装と合っている)=改訂不要 |
| E(architecture-v0.5) | v(#39 のフェーズ 3) | 語ヒット 45 行。現状どおり正しい(web の配信設計): 61,70,245,250,256,257,262,270,271,278,281,282,1133,1182,1337。当時の記録: 71,72,86,1144,1184,1209,1255,1256,1291,1292,1333。将来形・古い現状(#39): 143,145,162,301,308,309,328,329,332,656,1035,1269,1281,1348,1360,1373,1375,1378,1379 |
| ui-design/admin/dashboard-v0.1.md | 範囲外 | L217「`web` と `api` が同居する場合を含む」(画面仕様。#39 のフェーズ 2 で扱いうる) |
| apps・deploy ほか | vi | `ComponentId` の古い説明(FX-20)のみ。コードと生成物 4 ファイル。HO-55・HO-60 が扱うとしている |
| docs の他の文書 | — | 他は 0 件 |

## 8. BAPI-U-2 の検証

0002 の 6 章の結果は正しい。`servers`・`paths` は確認済み(`admin/app.py:164-168`、`tests/admin/test_openapi.py:602-606`、`tests/server/test_admin_openapi.py:91-96`、アーカイブ 0017:35・0021:59・0004:90)。入れ子のマウントとサブアプリの `FastAPI(root_path=…)` は未検証(コード 0 件。`middleware.py:87-88` も「入れ子は未検証」と明記)。外側アプリの `root_path` は `tests/server/test_mounts.py:193-216` で確定済み。HO-48(A L404)は既にこの内容。A L221・L553・L621 は `servers`・`paths` も含めて未検証と読める食い違いがあるので、P-7 のとおり直す。

## 9. 本フェーズで決めたこと(プランの前提の範囲内)

1. **「200 で normal」は書かない。実装どおり「2xx で normal」**(FX-11)。
2. A-11(BAPI-P-2 の「欠落は返さない」)は、設計変更ではなく実装・E 3.3 に合わせる訂正として P-1 の範囲で直す。BAPI-U-4(`/` の配置は未決)は状態を保つ(A-12・A-13)。
3. C の `WEB_URL` の追記(C-09・10・12・13・15・16・18・23・27)は、C 内の矛盾を避けるためプランの 3 章の列挙に加える。
4. A-32〜A-36(HO-34・36・37・40・41)は変えず、作業記録に残す(承認済みの範囲は HO-53〜57)。
5. A-24・A-25・A-09(語に当たらないが `web` の確認・`WEB_URL`・`depends_on` の事実)は、HO-59 の「静的配信の担当」の延長として直す。A 8 章冒頭(L277「compose・Dockerfile を作らない」)は 8 章全体が「要求」書きの性格なので変えない。
6. FX-20(`ComponentId` の説明)は範囲外のずれ(vi)として記録のみ。HO-55 の状態欄に「説明文は HO-60 で」と添える。

## 10. 次のアクション

0004(D の一覧)を保存後、フェーズ 1(C v0.5 と F v0.6)に進む。
