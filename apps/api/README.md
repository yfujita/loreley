# Loreley API

`api` コンポーネント。**Auth API**(ログインと API トークン。ベースパス `/api/auth/v1`)・**Admin API**(管理画面向け。ベースパス `/api/admin/v1`)・**Search API**(検索・取得向け。ベースパス `/api/search/v1`)を提供する。MCP Server は `api` には含まれず、別のコンテナ([apps/mcp](../mcp/README.md))で動き、Search API を HTTP で呼ぶ。設計は `docs/v0.x/system-design/api/` を正とする(`api-base-design-v0.10.md` が共通の設計、`admin/` が Admin API、`search/` が Search API の仕様書・アーキテクチャ・モジュール構成)。認証・認可の正本は `docs/v0.x/system-design/auth/` の `auth-design-v0.1.md` と追補の `auth-design-v0.2.md`・`auth-design-v0.3.md` で、組で読み、食い違うところは新しい版を正とする。上の文書と食い違うところは、この 3 つを正とする。本書は起動・設定・安全上の注意・テストの要点をまとめる。

実装と設計書(特に `admin/admin-api-module-structure-v0.1.md`)に細部の差がある場合は、差分と設計書の追従改訂の申し送りが `agent_tasks/20261123_implement_admin_api/` の作業記録にある。追従改訂が済むまでは実装を正とする。

## 1. 概要

- **提供するもの**: Auth API の 8 エンドポイント、Admin API の 20 エンドポイント、Search API の 3 エンドポイント(3 章)、ヘルスチェック `GET /healthz`
- **Admin API の性格**: 画面向けの窓口。文書・ジョブ・設定の索引は**読み取りだけ**で、データソースの操作(登録・更新・削除ジョブ・クロール起動・取消・ロック解放)はすべて Crawler の HTTP API を経由する。`api` が OpenSearch に書くのは、利用者とセッションの 2 つの索引だけ(`infrastructure/auth_store`)。Indexer には `GET /healthz` だけを呼ぶ
- **Search API の性格**: 検索画面・AI エージェント向けの窓口。OpenSearch は**読み取りだけ**で、Crawler・Indexer には接続しない。Admin API とは互いに import しない(共通部分は `common`・`infrastructure` に置く)
- **構成**: `main`(設定・ログ設定・組み立て・起動)、`config`(環境変数)、`server`(外側のアプリ。機能を載せる口)、`health`(ヘルスチェック)、`auth`(Auth API と、認証・認可の入口の検査)、`identity`(HTTP に依存しない認証の業務。初期管理者の作成と期限切れの掃除を含む)、`admin`(Admin API)、`search`(Search API)、`infrastructure`(OpenSearch・利用者の保存先・Crawler・死活確認の各クライアント)、`common`(エラー形式・アクセスログ・ログ設定など)
- **共通の挙動**: エラーは `{"error": {"code", "message", "retryable"}}`(任意で `details`)の JSON、未定義のパスは 404 `not_found`、未定義のメソッドは 405 `method_not_allowed`。アクセスログは自前(メソッド・ルートのテンプレート・ステータス・所要時間)で、`/healthz` は DEBUG。エラー応答・ログには入力値・認証情報・原本のパスを出さない。対話型ドキュメント(`/docs`・`/redoc`)と CORS はない
- **MVP の前提**: 単一ホスト・単一プロセス(ログインの試行制限はメモリに持つ)
- **Web UI の配信は `api` の役割ではない**: Web UI(`/admin/`)の静的配信と `/api/` の中継は、`web` コンテナ(Nginx。`apps/web`)が担う。`api` は静的ファイルを配信せず、イメージにも Web の成果物を含まない。EP-13 の `web` は、`LORELEY_API_WEB_URL` の `/healthz` を HTTP で確認した結果(2xx なら normal)を返す

## 2. 公開範囲と安全性(必ず読むこと)

**認証・認可の判定は `api` が行う**。利用者・初期管理者・失効・公開条件・復旧の手順は、[deploy/compose/README.md の「認証とユーザー」](../../deploy/compose/README.md#認証とユーザー)にまとめている。

| 対象 | 必要な状態 |
| --- | --- |
| Auth API | エンドポイントごと(ログインは認証なし) |
| Admin API | セッション(Cookie)の `admin` ロール。API トークン(Bearer)は受けない |
| Search API | セッション(Cookie)か、API トークン・代理トークン(Bearer)。セッションのトークンを Bearer で送ると 401。資格情報がない要求は、guest が有効なら guest として扱う。結果は利用者の閲覧範囲に絞る(`selected` の利用者には `score` を返さない) |

- 初回の変更が済んでいない利用者は、パスワードの変更とログアウトしかできない。初期管理者の作成が済むまで、3 つの API は 503(`setup_incomplete`)
- 書き込み(`POST`・`PUT`・`PATCH`・`DELETE`)を Cookie で行うときは、`Origin` が必須。ローカル構成(`PUBLIC_ORIGIN` が空)は `http://{Host}` でホストがループバックのとき、公開構成は `PUBLIC_ORIGIN` と一致するときだけ通る(違えば 403 `origin_not_allowed`)
- **組み込みの guest**: 資格情報の「なし」(いまの構成の名前の Cookie も Bearer もない)だけを guest にする。空・不正・期限切れの資格情報は 401 のまま。guest はロールが `user` で、検索・本文・データソース一覧・`me` だけに使える。認可を通った Search API の応答には `X-Loreley-Guest`(`1`=guest、`0`=ログイン中)を付ける
- **代理トークン**: `chat` と `mcp` にセッションを渡さないための、検索にだけ使えるトークン(3 章の「内部の口」)。権限は持たず、使うたびに元のセッションか guest を読み直すので、失効と閲覧範囲の変更は次の要求から効く。メモリにだけ持つので、`api` を再起動すると消える
- `/internal/` は `web`(Nginx)と `chat` が使う内部の口で、呼び出し元の確認も Origin の検査もない。得られるのは、送った資格情報(なければ guest)で検索できる範囲まで。`web` はブラウザの要求を中継しない。`api` を直接 publish するときは、この口も届く
- **既定は localhost のみ**。待ち受けの既定は `127.0.0.1`。compose では `api` をホストに公開せず、入口は `web`(`/api/`)だけ。**認証があるだけでは外部に公開しない**(TLS を持たない。条件は上のリンク先)
- `api` を直接 publish して使うときも、初期パスワードのままにしない。guest が有効なら、到達できる人は誰でも guest の閲覧範囲の文書を読める(ローカル構成の新規セットアップでは全部の文書)。`LORELEY_API_PUBLIC_ORIGIN` を設定する(公開構成で有効にして保存するまで guest は使えない)か、guest を無効にする
- `admin` ロールの利用者は、データソースの削除や `force_delete=true` でのクロール起動などの破壊的な操作ができる。`connector_config.root` には Crawler のコンテナから見える任意のパスを指定できるので、`admin` は信頼できる人に限る
- OpenSearch には認証がないので、ホストに公開しない。利用者・セッションの索引を書き換えられると、認証を迂回される
- OpenAPI の実行時の公開は既定で無効。有効にしても、各 API の認証の下になる(Auth API の OpenAPI はない)

## 3. 提供する API

要求と応答の形は、Auth API とユーザー管理(EP-16〜20)は認証・認可の設計書の 6・7 章を参照。

### Auth API

ベースパスは `/api/auth/v1`。

| メソッドとパス | 用途 |
| --- | --- |
| `POST /login`・`POST /logout` | ログイン(Cookie を発行)・ログアウト |
| `GET /me` | ログイン中の利用者(資格情報がなく guest が有効なら guest。`is_guest` で区別する) |
| `PUT /password` | 本人のパスワード変更(ほかのセッションと全 API トークンは無効になる) |
| `GET /tokens`・`POST /tokens`・`DELETE /tokens/{token_id}` | API トークンの一覧・発行・削除 |
| `GET /verify?view=user\|admin` | `web`(Nginx)の View の判定用(204・401・403) |

### 内部の口

| メソッドとパス | 用途 |
| --- | --- |
| `GET /internal/auth/v1/chat-credential` | `web`(Nginx の `auth_request`)向け。セッションの Cookie か guest に代わる代理トークン(60 分。残りが 30 分以上なら同じ値)を、応答ヘッダー `X-Loreley-Chat-Authorization` で返す。認証できないときも 204 で、ヘッダーを付けない(401 は `chat` が返す) |
| `GET /internal/auth/v1/delegated-credential` | `chat` 向け。Bearer の代理トークンが使えるかを、204・401・403(パスワードの変更が必要)で返す |

### Admin API

ベースパスは `/api/admin/v1`。仕様(リクエスト・レスポンス・エラー)は `docs/v0.x/system-design/api/admin/admin-api-v0.6.md`(1.1 が一覧)を参照。

| EP | メソッドとパス | 用途 |
| --- | --- | --- |
| EP-01 | `GET /sources` | データソース一覧 |
| EP-02 | `GET /sources/{source_id}` | データソース詳細 |
| EP-03 | `POST /sources` | データソース登録 |
| EP-04 | `PUT /sources/{source_id}` | データソース更新(全置換) |
| EP-05 | `POST /sources/{source_id}/delete-jobs` | データソース削除ジョブの起動・再実行(再実行は任意クエリ `rerun_of` に削除ジョブ ID を指定する。指定時だけ、対象が `deleting` で最新の削除ジョブが指定と一致し `failed` であることを検証し、満たさなければ 409 `delete_rerun_not_allowed`。指定なしは検証しない) |
| EP-06 | `POST /sources/{source_id}/crawl-jobs` | クロールの手動起動。本文の `resume_if_available`(既定 `false`)で、中断したクロールの途中再開を指定する |
| EP-07 | `POST /jobs/{job_id}/cancel` | ジョブの取消 |
| EP-08 | `DELETE /sources/{source_id}/lock` | ロック解放 |
| EP-09 | `GET /jobs` | ジョブ一覧 |
| EP-10 | `GET /jobs/{job_id}` | ジョブ詳細。`resume_if_available`(指定)と `resume`(再開したか、新規にした理由、再開元、引き継いだ件数)を含む。再開の条件は [apps/crawler](../crawler/README.md#中断したクロールの再開) |
| EP-11 | `GET /sources/{source_id}/documents` | 文書の確認(タブごと) |
| EP-12 | `GET /opensearch/cluster` | OpenSearch のクラスタ状態 |
| EP-13 | `GET /dashboard` | コンポーネントの死活 |
| EP-14 | `GET /meta` | cron のタイムゾーン・Dashboards の URL |
| EP-15 | `POST /opensearch/request` | OpenSearch への GET・HEAD の中継 |
| EP-16 | `GET /users` | ユーザー一覧 |
| EP-17 | `POST /users` | ユーザー登録(初回の変更が必須) |
| EP-18 | `GET /users/{username}` | ユーザー詳細 |
| EP-19 | `PUT /users/{username}` | ロール・有効・閲覧範囲の更新(全置換) |
| EP-20 | `PUT /users/{username}/password` | 仮パスワードの設定 |

### Search API

ベースパスは `/api/search/v1`。仕様(リクエスト・レスポンス・エラー)は `docs/v0.x/system-design/api/search/search-api-v0.2.md` を参照。

| EP | メソッドとパス | 用途 |
| --- | --- | --- |
| SEP-01 | `GET /documents` | 文書の検索(`q`・`source_ids`・`offset`・`limit`。キーワードなしは更新日時の降順。`offset + limit` は 10,000 以下) |
| SEP-02 | `GET /documents/{document_id}` | 文書 1 件の取得(本文の切り出し `offset`・`max_length`) |
| SEP-03 | `GET /sources` | 検索対象のデータソース一覧(文書数・最終完了日時) |

- 失敗は `400 invalid_request`(入力。`details.errors` に項目ごと)、`404 document_not_found`(SEP-02)、`503 unavailable`(OpenSearch の失敗はすべて。`retryable=true`)。OpenSearch の一時的な失敗(429・500・502・503・504・接続エラー)は、`OPENSEARCH_MAX_RETRIES`(既定 2)回まで再試行する
- **`digest`(本文の断片)の 1 断片は最大 300 コードポイント**(契約の上限。API が最初の当たりを中心に切り出し、省略記号は付けず、切り出したことを示す項目もない)。句読点・語区切りのない長い連続(漢字のみ・空白なしの ASCII など)では OpenSearch の断片が本文全体になる(5 MiB の文書で約 15.7 MB/3 ヒットを実測。`docs/v0.x/test-results/search-api-integration.md`)ため、OpenSearch のハイライトの処理と OpenSearch → api の転送量は減らない。減るのは api → クライアントの応答と api の JSON 化の負荷。切り出しのために、検索ごとに乱数つきのハイライトの目印を OpenSearch に渡す(応答・ログには出ない)
- 5 MiB 級の本文を連続して読むと、OpenSearch の親サーキットブレーカーが 429 を返し、Search・Admin とも 503 になりうる(同じ OpenSearch に依存し、分離されていない)。読み取りのタイムアウトも同じ 503 で返す(区別はログの `kind`・`status`)

ベースパスの外には、`GET /healthz`(`{"status":"ok"}`)がある。何にも接続せず、アプリケーションが受け付けを始めていれば 200 を返す(コンテナの `HEALTHCHECK` 用)。

## 4. 起動方法

必須の環境変数が 4 つある(5 章: `OPENSEARCH_URL`・`CRAWLER_URL`・`INDEXER_URL`・`WEB_URL`)。欠けていると、起動に失敗する。**起動時に OpenSearch・Crawler・Indexer・web へは接続しない**ので、これらが落ちていても `api` は起動する(接続できない状態は、各 EP の応答と EP-13 に出る)。

### ローカル

Python 3.12 と [uv](https://docs.astral.sh/uv/) を使う。

```sh
cd apps/api
uv sync
# compose は OpenSearch をホストに公開しないので、先に deploy/compose/README.md の
# 「OpenSearch・Indexer を一時的に publish する」の手順で 9203 に出す
LORELEY_API_OPENSEARCH_URL=http://localhost:9203 \
LORELEY_API_CRAWLER_URL=http://localhost:8001 \
LORELEY_API_INDEXER_URL=http://localhost:8000 \
LORELEY_API_WEB_URL=http://localhost:8090 \
  uv run python -m loreley_api.main
curl -s http://127.0.0.1:8080/healthz   # {"status":"ok"}
```

`python -m loreley_api.main` は単一プロセスで uvicorn を起動する(`--workers`・`--reload` は使わない)。既定の待ち受けは `127.0.0.1:8080`。Ctrl-C(SIGINT)・SIGTERM で停止する。

### Docker

ビルドコンテキストは `apps/api`。

```sh
docker build -t loreley-api apps/api
docker run --restart unless-stopped \
  --network <OpenSearch・Crawler・Indexer と共通のネットワーク> \
  -p 127.0.0.1:8080:8080 \
  -e LORELEY_API_OPENSEARCH_URL=http://opensearch:9200 \
  -e LORELEY_API_CRAWLER_URL=http://crawler:8001 \
  -e LORELEY_API_INDEXER_URL=http://indexer:8000 \
  -e LORELEY_API_WEB_URL=http://web:80 \
  loreley-api
```

- **公開範囲を広げない**(2 章)。上の例は、ポートをホストのループバック(`127.0.0.1`)にだけ publish している。`0.0.0.0` への publish(`-p 8080:8080`)はしない
- `--network` は、`http://opensearch:9200` のような名前を解決するために、各コンテナと同じネットワークを指定する。URL のホスト名は、実際のコンテナ名・サービス名に合わせる
- OpenSearch の認証・TLS、任意の死活確認先、`CRON_TIMEZONE` など、その他の設定は 5 章の環境変数で渡す。接続先・認証情報などは、イメージに焼き込まず実行時に環境変数で渡す(Docker の secrets や `_FILE` 形式は読めない)。環境変数は `docker inspect` で見えるので、その権限を絞る
- イメージは Python 3.12(slim。ベースイメージはタグとダイジェストで固定。運用は `Dockerfile` の冒頭のコメント)で、依存は `uv.lock` から入れる(dev 依存は含まない)。**非 root(uid 10001)** で動く
- コンテナでは `LORELEY_API_HOST=0.0.0.0` が設定済み(既定の `127.0.0.1` では外から届かない)。`LORELEY_API_PORT` を変えたら、公開するポートも合わせる
- `HEALTHCHECK` は `GET /healthz`(間隔 15 秒、タイムアウト 5 秒、起動猶予 10 秒、再試行 3 回)。ホストは `127.0.0.1` 固定。`LORELEY_API_HOST` を特定の IP や IPv6 に変えるなら、`HEALTHCHECK` も合わせる
- イメージは Web UI を含まない(Node のビルドステージもない)。Web UI の配信は `web` コンテナが担う。`web` が起動していない環境では、EP-13 の `web` は異常と表示される
- **compose では `api` をホストに公開しない**(`deploy/compose/compose.yaml` に `ports` がない)。ホストから `127.0.0.1:8080` にはつながらず、`web`(`127.0.0.1:8090` の `/api/`)経由で使う。確認は `docker compose ps`・`docker compose logs web api` と、コンテナ内から `docker compose exec api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/healthz').read())"`。上の `docker run` の例は compose を使わない単体の起動で、ホストの `127.0.0.1` に publish している

## 5. 環境変数

接頭辞は `LORELEY_API_`(下の表では省略)。実装は `src/loreley_api/config.py`、設計は `docs/v0.x/system-design/api/admin/admin-api-architecture-v0.6.md` の 7.2・7.3。空文字を未設定として扱うのは、`DASHBOARDS_HEALTH_URL`・`EMBEDDING_HEALTH_URL`・`LLM_HEALTH_URL`・`DASHBOARDS_URL`・`CRON_TIMEZONE` だけ(compose の `${VAR:-}` のような空文字の受け渡しを許す)。ほかの任意の変数(`OPENSEARCH_USERNAME`・`OPENSEARCH_PASSWORD`・`OPENSEARCH_CA_CERTS_PATH` など)に空文字を渡しても未設定にはならず、設定として検証される(たとえば認証情報の片方だけが空文字だと起動に失敗する)。

**必須**

| 変数 | 説明 |
| --- | --- |
| `OPENSEARCH_URL` | OpenSearch の接続先(`http`・`https`) |
| `CRAWLER_URL` | Crawler の接続先。**`http` だけ**。パス・クエリを持たない(`http://crawler:8001` の形。末尾の `/` は取り除く) |
| `INDEXER_URL` | Indexer の接続先(`/healthz` の確認だけに使う)。`CRAWLER_URL` と同じ形で、`http` だけ |
| `WEB_URL` | `web`(Nginx)の接続先(EP-13 の `web` の確認だけに使う)。`CRAWLER_URL` と同じ形で、`http` だけ。パス・クエリを持たない(末尾の `/` は取り除く)。確認先は `{WEB_URL}/healthz`(2xx で normal)。compose では `http://web:80` |

**待ち受けとログ**

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | 待ち受けるアドレス。コンテナのイメージでは `0.0.0.0` |
| `PORT` | `8080` | 待ち受けるポート(1〜65535) |
| `LOG_LEVEL` | `INFO` | ログ水準(`DEBUG`・`INFO`・`WARNING`・`ERROR`。小文字も可) |

**認証**

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `PUBLIC_ORIGIN` | 空(ローカル構成) | 利用者がブラウザで開く Origin。`https://ホスト[:ポート]` だけ(ほかは起動に失敗する)。Cookie の名前と属性、`Origin` の検査が変わる。`chat` の `LORELEY_CHAT_PUBLIC_ORIGIN` と同じ値にする |
| `INITIAL_ADMIN_PASSWORD` | 空(`admin`) | 初期管理者 `admin` のパスワード。`admin` 以外は 12〜128 文字(違えば起動に失敗する)。作成済みなら使わない |
| `USERS_INDEX_NAME` | `loreley-users` | 利用者の索引 |
| `SESSIONS_INDEX_NAME` | `loreley-sessions` | セッションと API トークンの索引 |

**OpenSearch**

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `OPENSEARCH_USERNAME`・`OPENSEARCH_PASSWORD` | なし | Basic 認証(セキュリティ有効時)。**両方指定するか、両方省略する**。パスワードはログ・エラーに出さない |
| `OPENSEARCH_VERIFY_CERTS` | `true` | 証明書の検証 |
| `OPENSEARCH_CA_CERTS_PATH` | なし | CA 証明書のパス |
| `OPENSEARCH_REQUEST_TIMEOUT_SECONDS` | `10` | 1 リクエストのタイムアウト(0 より大きく 120 以下) |
| `OPENSEARCH_MAX_RETRIES` | `2` | 読み取りの再試行回数(0〜5) |
| `SOURCES_INDEX_NAME` | `loreley-sources` | データソース設定の索引 |
| `JOBS_INDEX_NAME` | `loreley-jobs` | ジョブ・ロックなどの索引 |
| `DELETIONS_INDEX_NAME` | `loreley-deletions` | 削除記録の索引 |
| `SEARCH_INDEX_NAME` | `loreley-documents` | 検索インデックスの**エイリアス**(Search API が検索・取得に使う。Indexer の `LORELEY_INDEXER_SEARCH_INDEX_NAME` と同じ値。索引の実体名ではない) |

索引名は、上の 2 つを含めた 6 つが非空で互いに異なること。Crawler・Indexer の設定と同じ値にする。

**Crawler・死活確認**

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `CRAWLER_CONNECT_TIMEOUT_SECONDS` | `3` | Crawler への接続のタイムアウト(0 より大きく 60 以下) |
| `CRAWLER_RESPONSE_TIMEOUT_SECONDS` | `60` | Crawler の応答のタイムアウト(0 より大きく 600 以下) |
| `HEALTH_PROBE_TIMEOUT_SECONDS` | `3` | 死活確認 1 件のタイムアウト(0 より大きく 30 以下)。EP-13 全体の期限はこの値 + 1 秒 |
| `DASHBOARDS_HEALTH_URL`・`EMBEDDING_HEALTH_URL`・`LLM_HEALTH_URL` | なし | 任意のコンポーネントの確認先(完全な URL。`http`・`https`)。未設定なら EP-13 で `not_configured` になる。クエリに秘密を入れない |

**共通(Admin API・Search API)**

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `OPENAPI_ENABLED` | `false` | OpenAPI JSON の実行時公開(6 章)。両方の API に効く |

**Admin API 固有**

| 変数 | 既定値 | 説明 |
| --- | --- | --- |
| `DASHBOARDS_URL` | なし | ブラウザから到達できる OpenSearch Dashboards の URL(`http`・`https`)。EP-14 で返し、画面がリンクにする。未設定なら `null` |
| `CRON_TIMEZONE` | なし | cron のタイムゾーン(IANA 名。例 `Asia/Tokyo`)。EP-14 で返す。Crawler の `LORELEY_CRAWLER_TIMEZONE` と同じ値を渡す。未設定なら `null` |
| `ADMITTING_LOCK_GRACE_SECONDS` | `60` | ロック取得直後の猶予(0 より大きく 3600 以下)。Crawler の `LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS` と同じ値を渡す |

**URL の検証**: scheme は `http`・`https`(`CRAWLER_URL`・`INDEXER_URL`・`WEB_URL` は `http` だけ)、ホストあり、ユーザー情報(`user:pass@`)なし、フラグメント(`#...`)なし。認証情報は専用の変数で渡す。

**設定が不正なとき**: 起動に失敗して終了コード 1 で終わる。標準エラー出力には、**値を含まず**、項目名と検証の種別だけを出す(例: `loreley_api.config.ConfigError: invalid settings: port: int_parsing; opensearch_url: missing`)。ログは標準エラー出力に出る。

## 6. OpenAPI

- 実行時の公開は、既定で**無効**(`LORELEY_API_OPENAPI_ENABLED=false`)。無効のとき、`GET /api/admin/v1/openapi.json` と `GET /api/search/v1/openapi.json` は JSON の 404 を返す。`true` にすると、それぞれのパスで OpenAPI JSON を返す
- `/docs`・`/redoc`(対話型ドキュメント)は、設定にかかわらず常に無効
- フロントエンドの型生成などのために、**アプリを起動せず、外部に接続せずに**ファイルへ書き出せる。

  ```sh
  cd apps/api
  uv run python -m loreley_api.admin.openapi_export <出力パス>    # Admin API
  uv run python -m loreley_api.search.openapi_export <出力パス>   # Search API
  ```

  Admin API・Search API の JSON はどちらもリポジトリ(`apps/web/openapi/`)にコミットする(FARC-P-6、SFE-P-7)。置き場と、再生成の差分検査は、フロントエンドの型生成(`apps/web` の `npm run gen:api`・`npm run gen:api:check`)が行う

## 7. 開発・テスト

```sh
cd apps/api
uv sync                      # dev 依存(pytest、ruff、httpx2)を含めて入れる
uv run pytest
uv run ruff check
uv run ruff format --check
uv lock --check              # uv.lock が pyproject.toml と一致していること
```

結合テスト(compose で実 OpenSearch・実 Crawler・実 Indexer と動かす)は `tests/integration/api/`(`scripts/run-api-integration-test.sh`)。Search の 5 MiB 級の機能テスト・実測は環境変数で有効にする(同ディレクトリの README)。

`tests/architecture` は、モジュール間の依存(許可表)と、HTTP の規約(CORS なし・ルートは `async def`・`FastAPI(...)` の既定値)、読み取り専用の規則(OpenSearch へは読み取りだけ・死活確認は GET だけ)を AST で検査する。`admin` と `search` は互いに import しない。`search` の services・criteria・query・derivation は HTTP クライアントを import せず、OpenSearch へは読み取りだけを行う(`search/derivation` は純粋関数)。機能パッケージを足すときは、`tests/architecture/dependency_rules.py` の `FEATURE_PACKAGES` に追加する。
