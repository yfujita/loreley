# 調査: Nginx のアクセスログと検索語(HO-93)・ブラウザ履歴

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-08
- タスク: `20261208_create_search_view_design`(フェーズ R2)
- 依頼の要旨: Search View で検索条件(`q` など)を URL のクエリ文字列に反映した場合、検索語がどこに記録されるかを事実として確定し、HO-93(`docs/v0.x/system-design/api/api-base-design-v0.9.md` 9.2.16)の「推測」を事実か未確認に確定する。
- 対象バージョン:
  - Nginx: `nginx:1.30.8-alpine`(`apps/web/Dockerfile` の `NGINX_IMAGE`。ダイジェスト `sha256:8eb04fe3…` とタグの対応は未照合)。docker-nginx の `stable/alpine` → `stable/alpine-slim`(`FROM alpine:3.24`、`NGINX_VERSION 1.30.8`、`PKG_RELEASE 1`)
  - nginx の既定設定: pkg-oss のタグ `1.30.8-1` の `alpine/alpine/nginx.conf`
  - api: uvicorn 0.54.0(`apps/api/uv.lock`)、起動は `apps/api/src/loreley_api/main.py`
  - Vue Router 4 系の公式ガイド(2026-12-08 時点の公開版)、MDN(各ページの更新日は出典表)
- HO-93 で「推測」とされていた点: 「`default.conf`・Dockerfile・compose に `access_log` の指定がなく、公式イメージの既定でリクエスト行(クエリ文字列を含む)が出る」。

## 結論

止めた理由: 全論点(1〜3)に一次情報(公式ドキュメント・公式リポジトリのタグ付きファイル・リポジトリ内のコード)の根拠が付いた。ただし「ブラウザの閲覧履歴の一覧(グローバル履歴)に `replaceState` の URL が載るか」は、古いバグ報告(一次)しかなく、現行ブラウザでは未確認。

1. **HO-93 の推測は事実として確定できる。** 公式イメージの `/etc/nginx/nginx.conf`(pkg-oss 1.30.8-1)の `http` ブロックに `access_log /var/log/nginx/access.log main;` があり、`main` 形式は `"$request"` を含む。`$request` は「full original request line」で、クエリ文字列を含む。`/var/log/nginx/access.log` は Dockerfile で `/dev/stdout` へのシンボリックリンクなので、コンテナの標準出力(`docker logs`/`docker compose logs`)に出る。リポジトリの `default.conf` は `access_log` を書いていないので、`http` の設定がそのまま効く(解釈: nginx の設定の継承による。`server` に書かなければ `http` レベルの値が使われる)。
2. **記録されるリクエスト**:
   - ブラウザからの API 呼び出し `GET /api/search/v1/documents?q=...`: 呼び出すたびに Nginx のアクセスログに `"$request"` として残る(Search API は GET + クエリ文字列。`search-api-v0.1.md` の例)。
   - SPA の HTML 取得 `GET /search?q=...`: **ブラウザが HTTP リクエストを送ったときだけ**残る(URL の直接入力・ブックマーク・共有 URL・再読み込み・ブラウザ再起動後の復元)。アプリ内の `router.push`/`replace` は `pushState`/`replaceState` で、MDN のとおり「the browser won't attempt to load this URL」なので、その時点では Nginx にリクエストが行かない。
   - **Referer 経由でも残る**: `main` 形式は `"$http_referer"` も出す。既定の Referrer-Policy(`strict-origin-when-cross-origin`)は同一オリジンのリクエストに「origin, path, and query string」を送る。リポジトリに Referrer-Policy の設定は見当たらない。したがって、ページの URL が `/search?q=...` のとき、そのページから出る同一オリジンのリクエスト(API 呼び出し・`assets/` の取得など)の Referer にも `q` が入り、Nginx のログに残る(解釈: 仕様と設定の組み合わせからの導出。実機のログでは未確認)。
   - api(uvicorn)側: uvicorn のアクセスログは `access_log=False` で無効、自前のアクセスログはメソッド・ルートのテンプレート・ステータス・所要時間だけで、クエリ文字列を出さない(コードとテストで確認)。api のログには残らない。
   - Docker 側: 既定の json-file ドライバーは、ログを `max-size` 既定 `-1 (unlimited)` でローテーションせずに保持する。compose に `logging:` の指定はない(リポジトリ確認)。
3. **URL 反映の有無で変わるもの**: 検索のたびの API 呼び出し(GET + `q`)は、URL に反映しなくても Nginx のログに残る。URL 反映で**増える**のは、(a) Referer に `q` が入ること(同じリクエストのログ行に 2 回目の `q` が載る形。新しい記録先ではない)、(b) HTML 取得の行(直接アクセス・再読み込みのとき)、(c) ブラウザ側の記録(アドレスバー、セッション履歴(戻る/進む)、閲覧履歴の一覧・アドレスバーの候補、ブックマーク・共有した URL)。**サーバー側の記録先(Nginx の stdout→Docker のログ)は、URL 反映の有無で変わらない**。変わるのは主にブラウザ側。
4. **`pushState` / `replaceState`**: `pushState` はセッション履歴にエントリーを追加し、`replaceState` は現在のエントリーを置き換える。どちらもアドレスバーの URL は変わる(MDN の `replaceState` の例: 「cause the URL bar to display …」)。Vue Router の `router.push`/`router.replace` は、それぞれ `window.history.pushState`/`replaceState` に対応する(公式ガイド)。`replaceState` でも閲覧履歴の一覧(グローバル履歴)に URL が載ることを示す古いバグ報告(Firefox・Safari、Chrome も同様という報告)があるが、現行ブラウザでの挙動は未確認。

## 論点ごとの根拠

| 論点 | 答え | 根拠(URL・場所・短い引用) | 確度 |
|---|---|---|---|
| 1a. 公式イメージ 1.30.8-alpine の既定の `log_format`・`access_log` | `http` ブロックで `access_log /var/log/nginx/access.log main;`。`main` = `'$remote_addr - $remote_user [$time_local] "$request" ' '$status $body_bytes_sent "$http_referer" ' '"$http_user_agent" "$http_x_forwarded_for"'` | pkg-oss タグ `1.30.8-1` の `alpine/alpine/nginx.conf`: 「access_log /var/log/nginx/access.log main;」。docker-nginx `stable/alpine-slim/Dockerfile` は x86_64/aarch64 で nginx.org の apk(`nginx=${NGINX_VERSION}-r${PKG_RELEASE}`)を入れ、他アーキテクチャは `pkg-oss/archive/${NGINX_VERSION}-${PKG_RELEASE}.tar.gz` から作る。Dockerfile は nginx.conf を変更しない | 高(一次。ただし nginx.org の apk の中身は pkg-oss の同タグから作られる、という対応は Dockerfile の構成からの解釈) |
| 1b. 出力先 | `/var/log/nginx/access.log` → `/dev/stdout`(error は `/dev/stderr`) | `stable/alpine-slim/Dockerfile`: 「ln -sf /dev/stdout /var/log/nginx/access.log」 | 高(公式) |
| 1c. `$request` にクエリ文字列が含まれるか | 含まれる(元のリクエスト行そのもの) | nginx ngx_http_core_module「Embedded Variables」: `$request`「full original request line」、`$request_uri`「full original request URI (with arguments)」 | 高(公式) |
| 1d. nginx 本体の既定(参考) | `access_log` 未指定時の既定は `logs/access.log combined`。`combined` も `"$request"` と `"$http_referer"` を含む | ngx_http_log_module: 「Default: access_log logs/access.log combined;」、「The configuration always includes the predefined "combined" format.」 | 高(公式) |
| 1e. リポジトリの設定が既定を変えていないか | 変えていない。`apps/web/nginx/default.conf` に `access_log`・`log_format` なし。Dockerfile は `default.conf` を置き換えるだけで `nginx.conf` に触れない。compose の `web` に `logging:` なし | リポジトリ: `apps/web/nginx/default.conf`(全 88 行)、`apps/web/Dockerfile` 49 行目 `COPY nginx/default.conf /etc/nginx/conf.d/default.conf`、`deploy/compose/compose.yaml` 252〜265 行 | 高(コード確認) |
| 1f. 内部リダイレクト(`try_files … index.html`)時の記録 | ログ行は 1 行で、`$request` は元のリクエスト行(`/search?q=...`)のまま | ngx_http_log_module: 「Requests are logged in the context of a location where processing ends.」+ `$request` の定義(元のリクエスト行) | 高(公式。ログ行の中身は解釈) |
| 1g. SPA の HTML 取得 `/search?q=...` | ブラウザが実際に HTTP で取りに来たときだけ記録(直接アクセス・再読み込み・復元など)。アプリ内遷移では送られない | MDN `pushState`: 「the browser won't attempt to load this URL after a call to pushState(), but it may attempt to load the URL later, for instance, after the user restarts the browser」。MDN `replaceState`: 「won't cause the browser to load `bar2.html`」 | 高(公式) |
| 1h. API 呼び出し `/api/search/v1/documents?q=...` | 呼び出しごとに Nginx に記録(Search API は GET + クエリ) | `docs/v0.x/system-design/api/search/search-api-v0.1.md` 339 行の例「GET /api/search/v1/documents?q=…」+ 1a〜1c | 高 |
| 1i. Referer に `q` が入るか | ページ URL に `q` があれば、同一オリジンのリクエストの Referer に入り、`main` 形式の `"$http_referer"` で記録される | MDN Referrer-Policy: `strict-origin-when-cross-origin`「Send the origin, path, and query string when performing a same-origin request」、「This is the default policy if no policy is specified」。リポジトリの `apps/web` に Referrer-Policy の指定なし(grep) | 中〜高(仕様は公式。実機のログでは未確認) |
| 1j. `proxy_pass` 先(api)のログ | 残らない。uvicorn のアクセスログは無効、自前のアクセスログはルートのテンプレートだけ | `apps/api/src/loreley_api/main.py` 175〜181 行 `access_log=False`。`common/http/middleware.py` 3〜5 行「出すのはメソッド、ルートのテンプレート…ステータス、所要時間だけ」。テスト `apps/api/tests/search/routers/test_secret_output.py` 244 行 `test_the_access_log_has_the_route_template_and_never_the_real_path_or_the_query` | 高(コード・テスト名で確認。テストは実行していない) |
| 1k. Docker ログの保持 | 既定でローテーションなし(無制限) | Docker docs json-file: max-size「Defaults to -1 (unlimited)」、「By default, Docker captures the standard output (and standard error) of all your containers」 | 高(公式。json-file が既定ドライバーである旨の明記は取得範囲では確認できず、ホスト上の保存パスも未確認) |
| 2a. `pushState` と `replaceState` の違い | `pushState` はセッション履歴にエントリーを追加、`replaceState` は現在のエントリーを置換 | MDN `pushState`: 「adds an entry to the browser's session history stack」。MDN `replaceState`: 「modifies the current history entry, replacing it」。WHATWG HTML 7.2.5: pushState「Adds a new entry into session history」、replaceState「Updates … the active session history entry」 | 高(公式・仕様) |
| 2b. アドレスバー | どちらでもアドレスバーの URL は変わる | MDN `replaceState` の例: 「This will cause the URL bar to display `https://www.mozilla.org/bar2.html`」(`pushState` の頁には明記なし。同じ例の前段で `pushState` を使う) | 高 |
| 2c. 閲覧履歴の一覧(グローバル履歴) | `pushState` の URL は残る見込み。`replaceState` でも載るという報告がある(Firefox・Safari、Chrome も同様との報告) | Mozilla Bug 753264「history.replaceState creates NEW history items」(NEW のまま)、Justin Lebar: 「The URL gets added to global history, but not shistory.」。WebKit Bug 142151(2015、NEW): 「Chrome appears to have the same behaviour for history.replaceState」 | 低〜中(一次だが 2012〜2017 年の報告。現行ブラウザは未確認。仕様はグローバル履歴を規定していない(Brady Eidson「Safari decides what entires to show in its history menu」)) |
| 2d. Vue Router との対応 | `router.push` ↔ `pushState`(履歴に追加)、`router.replace` ↔ `replaceState`(置換)。`query: {…}` でクエリ文字列になる | Vue Router ガイド「Programmatic Navigation」: push「pushes a new entry into the history stack」、replace「without pushing a new history entry」、`window.history.pushState`・`replaceState`・`go` の対応、例「/register?plan=private」 | 高(公式) |
| 3. URL 反映の有無で変わるもの | サーバー側(Nginx→stdout→Docker ログ)の記録は反映しなくても API 呼び出しで残る。反映で増えるのは Referer の `q`、HTML 取得の行、ブラウザ側の記録 | 上記 1a〜2d からの整理 | 中〜高(整理は解釈。各要素は上記根拠) |

## 補足

- `main` 形式は `$remote_addr`・`$http_user_agent`・`$http_x_forwarded_for` も出すため、検索語とアクセス元(MVP ではホストのループバック経由)が同じ行に並ぶ。
- nginx は `log_format` の既定 `escape=default` で `"`・`\`・制御文字などをエスケープする(既定値の詳細は本調査では原文未確認)。ブラウザは非 ASCII の検索語をパーセントエンコードして送るため、ログには `%E7%B5%8C…` の形で残り、復号すれば読める(解釈)。
- 抑止の選択肢(参考。判断は運用設計): `/api/search/` の location で `access_log off;`、または `$request` の代わりに `$uri`(クエリを含まない)を使う `log_format`。Referer も出さない形式にしないと、ページ URL の `q` は残る。Referrer-Policy を `same-origin` 以外(例 `no-referrer`)にする手もある。いずれも HO-93 のとおり本タスクのスコープ外。
- `default.conf` は現在 `location / { return 404; }` のため `/search` は未定義。Search View の置き場が決まってから、HTML 取得の行の URL が確定する。404 でもアクセスログには記録される(解釈: ログはステータスに関係なく出る。`main` は `$status` を出す)。

## 出典

| 情報 | URL | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| docker-nginx stable/alpine-slim Dockerfile(1.30.8、symlink、pkg-oss) | https://github.com/nginx/docker-nginx/blob/master/stable/alpine-slim/Dockerfile | 2026-12-08 取得時点の master(`NGINX_VERSION 1.30.8`) | 公式 | 開いて確認 |
| docker-nginx stable/alpine Dockerfile(`FROM nginx:1.30.8-alpine-slim`) | https://github.com/nginx/docker-nginx/blob/master/stable/alpine/Dockerfile | 同上 | 公式 | 開いて確認 |
| pkg-oss 1.30.8-1 の nginx.conf(`main`・`access_log`) | https://github.com/nginx/pkg-oss/blob/1.30.8-1/alpine/alpine/nginx.conf | タグ 1.30.8-1 | 公式 | 開いて確認 |
| pkg-oss master の nginx.conf(同内容) | https://github.com/nginx/pkg-oss/blob/master/alpine/alpine/nginx.conf | master | 公式 | 開いて確認 |
| nginx ngx_http_log_module(既定、combined) | https://nginx.org/en/docs/http/ngx_http_log_module.html | 不明 | 公式 | 開いて確認 |
| nginx ngx_http_core_module(`$request` など) | https://nginx.org/en/docs/http/ngx_http_core_module.html | 不明 | 公式 | 開いて確認 |
| MDN History.pushState() | https://developer.mozilla.org/en-US/docs/Web/API/History/pushState | 2025-06-23 更新 | 公式(準) | 開いて確認 |
| MDN History.replaceState() | https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState | 2025-03-27 更新 | 公式(準) | 開いて確認 |
| WHATWG HTML 7.2.5 The History interface | https://html.spec.whatwg.org/multipage/nav-history-apis.html | Living Standard | 公式 | 開いて確認(「URL and history update steps」の本文は取得範囲外で未確認) |
| Vue Router Programmatic Navigation | https://router.vuejs.org/guide/essentials/navigation.html | 不明 | 公式 | 開いて確認 |
| MDN Referrer-Policy | https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy | 2026-09-04 更新 | 公式(準) | 開いて確認 |
| Docker json-file logging driver | https://docs.docker.com/engine/logging/drivers/json-file/ | 不明 | 公式 | 開いて確認 |
| Mozilla Bug 753264(replaceState とグローバル履歴) | https://bugzilla.mozilla.org/show_bug.cgi?id=753264 | 約 14 年前起票、約 3 年前更新 | 一次 | 開いて確認 |
| WebKit Bug 142151(Safari/Chrome の replaceState とグローバル履歴) | https://bugs.webkit.org/show_bug.cgi?id=142151 | 2015-03-01 起票、2017-01-18 更新 | 一次 | 開いて確認 |
| リポジトリ: `apps/web/nginx/default.conf`、`apps/web/Dockerfile`、`deploy/compose/compose.yaml`、`apps/api/src/loreley_api/main.py`、`apps/api/src/loreley_api/common/http/middleware.py`、`docs/v0.x/system-design/api/search/search-api-v0.1.md` | (ローカル) | 基準 SHA `c778976` 時点 | 一次 | 読んで確認 |

## 見つからなかったもの・取れなかったもの

- 現行の Chrome・Firefox・Safari で、`replaceState`/`pushState` で変えた URL が閲覧履歴の一覧(chrome://history など)にどう載るかの公式文書。探した切り口: MDN、WHATWG(グローバル履歴は規定外)、ブラウザのバグトラッカー。古いバグ報告しか見つからなかった。確かめるなら実機確認が要る。
- `nginx:1.30.8-alpine` のダイジェスト `sha256:8eb04fe3…` が docker-nginx の master の Dockerfile と同じビルドであることの照合(Docker Hub のタグとダイジェストの対応は見ていない)。
- 公式イメージの entrypoint スクリプト(`/docker-entrypoint.d/` の 10〜30 番)が `nginx.conf` の `access_log` を書き換えないことの原文確認(Dockerfile は COPY のみ。スクリプト本体は開いていない。解釈: 名前から、IPv6 の listen・resolver・テンプレートの envsubst・worker 数の調整で、ログには触れない)。
- Docker の既定ログドライバーが json-file である旨の明記と、ホスト上の保存パス(取得した json-file の頁からは確認できなかった)。
- 実機(`docker compose logs web`)でのログ行の確認はしていない。

## 確度と不確かな点

- 確認済み(一次・公式): 公式イメージの `main` 形式と `access_log` の出力先(pkg-oss 1.30.8-1 のタグで確認)、stdout へのシンボリックリンク、`$request` がクエリを含むこと、`pushState`/`replaceState` の違い、Vue Router の対応、Referrer-Policy の既定、api のアクセスログがクエリを出さないこと(コード)。
- 解釈を含むもの: nginx.org の apk の `nginx.conf` が pkg-oss の同タグのものであること(Dockerfile の構成から)、Referer 経由で `q` が残ること(仕様からの導出、実機未確認)、「URL 反映で増えるもの」の整理。
- 確度が低いもの: `replaceState` の URL がブラウザの閲覧履歴の一覧に載るか(2012〜2017 年のバグ報告のみ)。
- 依頼者の判断に要る点: URL に反映しなくても API 呼び出し(GET)でサーバー側に `q` が残る。サーバー側の記録を避けたいなら、URL 反映の有無ではなく、Nginx のログ設定(または API を POST にする等)の問題になる。URL 反映で増えるのは主にブラウザ側の記録(アドレスバー・セッション履歴・閲覧履歴・共有 URL)と Referer。
