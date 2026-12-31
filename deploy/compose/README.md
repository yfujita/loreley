# deploy/compose

OpenSearch・Indexer・Crawler・api・web・mcp・chat を起動する compose 構成(MVP)。`compose.yaml` が `opensearch`・`opensearch-init`・`indexer`・`crawler`・`api`・`web`・`mcp`・`chat` の 8 サービスを定義する。

> **確認状況**: 特記がない限り、次の環境で実機確認した事実だけを書いている。「未確認」「想定(未確認)」と書いた箇所は、実機で確認していない。
>
> - 確認環境: macOS(x86_64)、Docker 20.10.13(Docker Desktop。VM のメモリ約 3.8GiB、CPU 2)、docker compose v2.3.3
> - 結合テスト(`tests/integration/indexer`・`tests/integration/crawler`・`tests/integration/api`・`tests/integration/mcp`・`tests/integration/chat`)は、この構成を専用のプロジェクト名 `loreley-it` で起動して実行する。手順と結果は [tests/integration/indexer/README.md](../../tests/integration/indexer/README.md)・[tests/integration/crawler/README.md](../../tests/integration/crawler/README.md)・[tests/integration/api/README.md](../../tests/integration/api/README.md)・[tests/integration/mcp/README.md](../../tests/integration/mcp/README.md)・[tests/integration/chat/README.md](../../tests/integration/chat/README.md) を参照
> - `chat` サービス(2026-12-25 に追加)の確認は、Chat の結合テストの一括スクリプトによる。この結合テストの LLM はスタブ。実際の LLM との接続は、下の「Chat」に書いた内容を手動で確認した
> - `crawler` サービス(2026-11-16 に追加)の確認は、Crawler の結合テストの手動起動と一括スクリプトによる(結果は [crawler-integration.md](../../docs/v0.x/test-results/crawler-integration.md))。`docker compose up -d --build`(サービス名なし)を `.env` の設定なしで直接実行した確認は未実施(`--env-file` を指定した起動は、2026-12-23 に確認した。下の `mcp` の項目)
> - `api` サービス(2026-11-25 に追加)の確認は、`docker compose config` による環境変数の展開と publish 先の確認、および Admin API の結合テストの一括スクリプトによる(結果は [admin-api-integration.md](../../docs/v0.x/test-results/admin-api-integration.md))。`docker compose up -d --build`(サービス名なし)を `.env` の設定なしで、`api` を含めて直接実行した確認は未実施(`--env-file` を指定した起動は、2026-12-23 に確認した。下の `mcp` の項目。結合テストのスクリプトは、サービス名を指定して起動する)
> - `web` サービス(2026-11-26 に追加)の確認は、専用のプロジェクト名で `compose.yaml` だけを起動した実機確認(Nginx → 実 `api`)と、Admin API の結合テスト(`web` は実物を起動する)による。確認した内容は、`/admin/` の配信と SPA のフォールバック、`/api/` の中継(読み取り・書き込み)、`job_id` の `%2F`・`%2E` の保持、1 MiB 超の本文が `api` の JSON 400 になること、`api` 停止中の HTML の 502、`crawler` を `docker pause`(応答しない状態)にしたとき、約 60 秒で `api` の JSON 504(`crawler_response_lost`)が返ること(`stop` した場合は未確認)、`web` の停止・起動に伴う EP-13 の `web` の状態の変化
> - `mcp` サービス(2026-12-23 に追加)の確認は、MCP Server の結合テストの一括スクリプトによる([tests/integration/mcp/README.md](../../tests/integration/mcp/README.md))。`docker compose up -d --build`(サービス名なし)は、専用のプロジェクト名と `--env-file` を指定した起動で、`mcp` を含む各サービスが healthy になることを確認した(2026-12-23)

## 構成

| サービス | 役割 | ホストへの公開 |
| --- | --- | --- |
| `opensearch` | 検索インデックスと Store 層のバックエンド(単一ノード、セキュリティ無効)。公式イメージに日本語解析のプラグインを加えた独自イメージ `loreley-opensearch` を `infra/opensearch/Dockerfile` からビルドする | なし(手元の開発では「[OpenSearch・Indexer を一時的に publish する](#opensearchindexer-を一時的に-publish-する開発用)」) |
| `opensearch-init` | インデックス(`loreley-documents-000001` とエイリアス `loreley-documents`、`loreley-deletions`、`loreley-jobs`、`loreley-sources`、`loreley-crawl-state`、`loreley-users`、`loreley-sessions`)を作る使い捨てコンテナ。冪等。作成後は終了する | なし |
| `indexer` | `apps/indexer` をビルドして起動。`opensearch` が healthy で、`opensearch-init` が正常終了してから起動する。認証がない | なし |
| `crawler` | `apps/crawler` をビルドして起動。`opensearch` が healthy、`opensearch-init` が正常終了、`indexer` が healthy になってから起動する。検索対象のディレクトリを `:ro` で mount する(後述の「`crawler` サービス」) | なし(設計書どおり。結合テストの上書き `tests/integration/crawler/compose.test.yaml` だけが `127.0.0.1:8001` に publish する。後述「ループバックのみ公開する理由」) |
| `api` | `apps/api`(Admin API)をビルドして起動。`opensearch` が healthy、`opensearch-init` が正常終了してから起動する。`crawler`・`indexer`・`web` は待たない(後述の「`api` サービス」)。管理の API はログインが要り、検索の API は API トークンか、ログイン(guest が有効なら不要)で使う | なし(コンテナ間の `api:8080` だけ。`web` が `/api/` で中継する。結合テストの上書き `tests/integration/api/compose.test.yaml` だけが `127.0.0.1:8080` に publish する) |
| `web` | `apps/web` をビルドして起動(Nginx。Search View(`/search/`)・Chat View(`/chat/`)・Admin View(`/admin/`)の静的配信と、`/api/` の `api`・`chat` への中継)。`api` が healthy になってから起動する(後述の「`web` サービス」)。`/admin/` はログインが要り、`/search/`・`/chat/` は guest が有効ならログインなしで使える(「[ログインなしの利用(guest)](#ログインなしの利用guest)」) | `127.0.0.1:8090`(コンテナ内は 80 固定) |
| `mcp` | `apps/mcp` をビルドして起動(AI エージェント向けの MCP Server。Search API を呼ぶ読み取り専用)。`api` が healthy になってから起動する(後述の「`mcp` サービス」)。API トークンが要る | `127.0.0.1:8003`(コンテナ内は 8003 固定) |
| `chat` | `apps/chat` をビルドして起動(Chat API。社内文書についての質問に、外部の LLM と `mcp` の Tool を使って回答する。既定は無効)。`mcp` が healthy になってから起動する(後述の「Chat」)。ログインするか、guest が有効なら使える | なし(`web` が `/api/chat/` で中継する) |

スキーマ、init スクリプト、`opensearch` の Dockerfile は `infra/opensearch/` にある。

## 前提

- Docker と docker compose v2(確認した版: Docker 20.10.13、compose v2.3.3。`up --wait` は使わない。後述)
- Docker に割り当てるメモリは **4GB 以上を推奨**。OpenSearch の JVM ヒープは既定 512m(最大 512MiB を実測で確認)で、Docker VM のメモリが約 4GB の環境を想定している。確認環境(約 3.8GiB)でのアイドル時の使用メモリは、OpenSearch 約 855MiB、Indexer 約 56MiB(OpenSearch 2.19.7 での測定。Crawler と 3.9.0 の使用量は測定していない)。OpenSearch・Indexer・Crawler を同時に起動して、Crawler の結合テストは全件成功した。ほかの重いコンテナを同時に動かさない
- ホストのポート `8090`(web)・`8003`(mcp)が空いていること(`.env` で変えられる)。OpenSearch・Indexer・Crawler・api はホストに公開しない(結合テストの実行時だけ、OpenSearch は `9203`、Indexer は `8000`、Crawler は `8001`、api は `8080`)
- `opensearch` のイメージのビルドには、`artifacts.opensearch.org` への接続が必要(プラグインを取得する)。実行時は不要
- `web` のイメージのビルドには、npm レジストリへの接続が必要(Node のビルドステージで `npm ci` を実行する)。実行時の `web` は外部と通信しない
- **未確認**(Mac でのみ実施):
  - Linux の `vm.max_map_count`。262144 未満だと OpenSearch が起動しない場合がある。必要なら `sysctl -w vm.max_map_count=262144`(Docker Desktop(Mac)では必要なかった)。`scripts/run-indexer-integration-test.sh` は、Linux で値が低いと警告を出す(この警告も未確認)
  - SELinux が有効なホスト。`opensearch-init` は `infra/opensearch` を bind mount(読み取り専用)で読むため、SELinux のラベルによっては読めない場合がある(`:z` の要否は未確認)

## 設定(`.env`)

`.env` は任意。無くても既定値で動く。変えたいときだけ作る。

```sh
cd deploy/compose
cp .env.example .env
```

| 変数 | 既定 | 説明 |
| --- | --- | --- |
| `OPENSEARCH_VERSION` | `3.9.0` | OpenSearch の版。ベースの公式イメージのタグ、プラグインの版、独自イメージのタグ(`loreley-opensearch:<版>`)に使う |
| `OPENSEARCH_HEAP_SIZE` | `512m` | JVM ヒープ(`-Xms` と `-Xmx` の両方に使う) |
| `LORELEY_PUBLIC_ORIGIN` | 空(ローカル構成) | 利用者がブラウザで開く Origin(`https://ホスト[:ポート]` だけ。`http` やパスつきは起動エラー)。`api` と `chat` に渡る。外に公開するときは必ず設定する(「[外部に公開するときの条件](#外部に公開するときの条件)」) |
| `LORELEY_INITIAL_ADMIN_PASSWORD` | 空(`admin` になる) | 最初に作る管理者 `admin` のパスワード(**秘密値**)。`admin` 以外を指定するときは 12〜128 文字。作成済みなら使わない(「[初期管理者とログイン](#初期管理者とログイン)」) |
| `LOG_MAX_SIZE` | `50m` | コンテナログの 1 ファイルの大きさの上限(`k`・`m`・`g`)。全サービス共通。下の「コンテナログの上限」 |
| `LOG_MAX_FILE` | `5` | 保持するログファイル数(現在のファイルを含む。1 以上)。全サービス共通 |
| `INDEXER_LOG_LEVEL` | `INFO` | Indexer のログレベル |
| `INDEXER_SUMMARY_ENABLED` | `false` | 要約生成の有効化。下の「要約(LLM)」を読むこと |
| `INDEXER_LLM_BASE_URL` | 空 | LLM の接続先(`/v1` まで)。有効時は必須 |
| `INDEXER_LLM_API_KEY` | 空 | LLM の API キー(**秘密値**)。認証が不要なら空 |
| `INDEXER_LLM_MODEL` | 空 | モデル名。有効時は必須 |
| `INDEXER_LLM_TIMEOUT_SECONDS` | `60` | タイムアウト(秒。段階ごと。応答の本文の読み取りは全体でもこの秒数まで。600 以下) |
| `INDEXER_LLM_MAX_COMPLETION_TOKENS` | `4096` | 出力トークン数の上限(推論トークンを含む。128000 以下) |
| `CRAWLER_LOG_LEVEL` | `INFO` | Crawler のログレベル |
| `LORELEY_COMPOSE_SUBNET` | `10.231.47.0/24` | `backend` ネットワークの範囲(CIDR)。Crawler の Web Connector はこの範囲への接続を拒否する。変えるときは「[内部ネットワークと Web Connector](#内部ネットワークと-web-connector)」の手順を行う |
| `LORELEY_COMPOSE_FRONTEND_SUBNET` | `10.231.49.0/24` | `frontend` ネットワークの範囲(CIDR)。扱いは同上 |
| `WEB_HOST_PORT` | `8090` | web のホスト側ポート(バインドは常に `127.0.0.1`)。api はホストに公開しないので、対応する変数はない |
| `API_LOG_LEVEL` | `INFO` | api のログレベル |
| `MCP_HOST_PORT` | `8003` | mcp のホスト側ポート(バインドは常に `127.0.0.1`)。変えたら、クライアントに登録した URL も変える。80 は使えない(すべての要求が 421 になる) |
| `MCP_LOG_LEVEL` | `INFO` | mcp のログレベル |
| `MCP_ALLOWED_ORIGINS` | 空 | mcp が許可する Origin(カンマ区切り。`http(s)://ホスト[:ポート]` か `http(s)://ホスト:*`)。空なら、Origin を送る要求をすべて 403 で拒否する。Claude Code は Origin を送らないので、空のままで使える |
| `MCP_ALLOWED_HOSTS` | `mcp:8003` | mcp がループバックに加えて許可する Host(カンマ区切り。`ホスト`・`ホスト:ポート`・`ホスト:*`。ホスト名のワイルドカードは不可(`ホスト:*` は可)。80・443 で受ける名前はポートなしで書く)。未設定でも空でも `mcp:8003` になる。値を書くと既定を置き換えるので、**`mcp:8003` を残して足す**(消すと Chat が使えなくなる)。ループバックは常に許可する。ポートの公開範囲は変わらない。注意は表の下 |
| `CHAT_LOG_LEVEL` | `INFO` | chat のログレベル |
| `CHAT_ENABLED` | `false` | Chat の有効化。下の「Chat」を読むこと |
| `CHAT_LLM_BASE_URL` | 空 | Responses API に対応した接続先(`/v1` まで)。有効時は必須 |
| `CHAT_LLM_API_KEY` | 空 | LLM の API キー(**秘密値**)。認証が不要なら空 |
| `CHAT_LLM_MODEL` | 空 | モデル名。有効時は必須 |
| `CHAT_LLM_REASONING_EFFORT` | 空(送らない) | 推論の強さ。使える値は接続先とモデルによる(値は検査せずに送る) |
| `CHAT_LLM_MAX_CALLS` | `20` | 1 つの質問で LLM を呼ぶ回数の上限(3〜100) |
| `CRAWLER_DOCUMENTS_DIR` | `./documents` | Crawler が読む検索対象のディレクトリ(ホスト側のパス)。コンテナ内では `/data/documents` に読み取り専用で mount される。**注意点は「`crawler` サービス」を参照** |
| `LORELEY_JOBS_INDEX_NAME` | `loreley-jobs` | `loreley-jobs` の索引名。`opensearch-init`・Indexer・Crawler・api に同じ値が渡る |
| `LORELEY_SOURCES_INDEX_NAME` | `loreley-sources` | `loreley-sources` の索引名。`opensearch-init`・Crawler・api に同じ値が渡る。`LORELEY_JOBS_INDEX_NAME` とは別の名前にする |
| `LORELEY_DELETIONS_INDEX_NAME` | `loreley-deletions` | 削除記録の索引名。`opensearch-init`・Indexer・api に同じ値が渡る |
| `LORELEY_SEARCH_INDEX_ALIAS` | `loreley-documents` | 検索インデックスの**エイリアス**。`opensearch-init`(`SEARCH_INDEX_ALIAS`)・Indexer(`LORELEY_INDEXER_SEARCH_INDEX_NAME`)・api(`LORELEY_API_SEARCH_INDEX_NAME`)に同じ値が渡る。`opensearch-init` が作る実体名(`SEARCH_INDEX_NAME`。既定 `loreley-documents-000001`)とは別物で、実体名は Indexer・api に渡さない |
| `LORELEY_CRAWL_STATE_INDEX_NAME` | `loreley-crawl-state` | クロール状態(途中再開に使う)の索引名。`opensearch`(自動作成の除外)・`opensearch-init`・Crawler に同じ値が渡る。`LORELEY_JOBS_INDEX_NAME`・`LORELEY_SOURCES_INDEX_NAME` とは別の名前にする |
| `LORELEY_USERS_INDEX_NAME` | `loreley-users` | 利用者の索引名。`opensearch`(自動作成の除外)・`opensearch-init`・api に同じ値が渡る |
| `LORELEY_SESSIONS_INDEX_NAME` | `loreley-sessions` | セッションと API トークンの索引名。渡し先は同上。api は、索引名 6 つが互いに異なることを起動時に確かめる |
| `LORELEY_CRON_TIMEZONE` | `UTC` | cron を解釈するタイムゾーン(IANA 名)。Crawler(`LORELEY_CRAWLER_TIMEZONE`)と api(`LORELEY_API_CRON_TIMEZONE`)に同じ値が渡る。ずれると、画面の表示と実際の実行時刻がずれる |
| `LORELEY_ADMITTING_LOCK_GRACE_SECONDS` | `60` | 受付途中のロックの猶予(秒)。Crawler(`LORELEY_CRAWLER_ADMITTING_LOCK_GRACE_SECONDS`)と api(`LORELEY_API_ADMITTING_LOCK_GRACE_SECONDS`)に同じ値が渡る。ずれると、ロック状態の表示と Crawler の拒否がずれる(データは壊れない) |
| `INDEXER_MAX_RAW_BYTES` ほか 5 項目 | Indexer のコードの既定値 | Indexer の上限(`INDEXER_MAX_RAW_BYTES`・`INDEXER_MAX_BATCH_DOCUMENTS`・`INDEXER_MAX_BATCH_BYTES`・`INDEXER_MAX_REQUEST_BODY_BYTES`・`INDEXER_MAX_LAST_SEEN_IDS`・`INDEXER_SKIP_OVERSIZE_ID_LIMIT`)。Indexer と Crawler の両方に同じ値が渡る。既定値と意味は `.env.example` |

`MCP_ALLOWED_HOSTS` に足すのは、利用者か compose が名前解決を管理している名前だけにする。第三者が解決先を変えられる名前を足すと、その名前を使った DNS rebinding への守りが Origin の検証だけになるので、同じ名前を `MCP_ALLOWED_ORIGINS` に足さない。

秘密値は `LORELEY_INITIAL_ADMIN_PASSWORD`・`INDEXER_LLM_API_KEY`・`CHAT_LLM_API_KEY`。`.env` は `.gitignore` の対象で、コミットしない。コンテナの環境変数として渡すので、`docker inspect` と `docker compose config` の出力に**値がそのまま出る**(出力を共有しない。Docker を操作できる権限を絞る)。シェルの同名の環境変数は `.env` より優先される。

## 認証とユーザー

管理画面と管理の API はログインが要る。検索と Chat は、組み込みの利用者 `guest` が有効ならログインなしでも使える(設計は [auth-design-v0.1.md](../../docs/v0.x/system-design/auth/auth-design-v0.1.md) と、guest の追補 [auth-design-v0.2.md](../../docs/v0.x/system-design/auth/auth-design-v0.2.md)、コンテナ間の分離の追補 [auth-design-v0.3.md](../../docs/v0.x/system-design/auth/auth-design-v0.3.md))。

| 使う側 | 認証の方法 |
| --- | --- |
| ブラウザ(Search View・Chat View・Admin View) | `/account/login` でログインする(Cookie のセッション。発行から 12 時間で、延長しない)。Search View と Chat View は、guest が有効ならログインしなくても使える |
| MCP クライアント | 利用者ごとの API トークン(`Authorization: Bearer lrly_…`) |

利用者のロールは 2 つで、`admin` は Admin View と Admin API を使え、`user` は検索・Chat・MCP だけを使える。検索できるデータソースは、ロールとは別に利用者ごとに決める(「すべて」か、選んだもの。新しい利用者は、選ばなければ何も見えない)。管理者も、検索では自分の閲覧範囲に従う。削除したデータソースを同じ ID で登録し直すと、利用者に付いていたそのデータソースの権限は外れる。

### 初期管理者とログイン

`api` は、起動後に管理者 `admin`(閲覧範囲は「すべて」)がなければ作る。作り終わるまで、Auth・Admin・Search API は 503(`setup_incomplete`)を返し、画面も使えない。

- **初期パスワード**: `LORELEY_INITIAL_ADMIN_PASSWORD` の値。空なら `admin`。どちらも、**初回ログインで変更が必須**(変更するまで、ほかの画面と API は使えない)
- **手順**: <http://127.0.0.1:8090/> を開く → ログイン画面で `admin` と初期パスワードを入力 → 新しいパスワード(12〜128 文字)を設定する
- `admin` がすでにあれば、再起動しても、パスワード・ロール・状態を上書きしない
- **ほかの利用者**: Admin View の「ユーザー」で、ユーザー名・仮パスワード・ロール・閲覧範囲を指定して登録する。仮パスワードは本人に伝える(初回ログインで変更が必須)。利用者は削除できない(無効にする)
- **失効**: 利用者の無効化・仮パスワードの設定・本人のパスワード変更で、その利用者のログイン中の画面と **API トークンがすべて**無効になる。ロールと閲覧範囲の変更は、次の操作から反映する(再ログインは不要)
- **ログインの制限**: 同じユーザー名で 5 回続けて失敗すると、60 秒間拒否する(429)

### ログインなしの利用(guest)

ログインしていない利用者は、組み込みの利用者 `guest` として扱う。guest ができるのは、検索、本文の表示、データソースの一覧、Chat(有効なとき)だけで、見えるのは guest の閲覧範囲の文書だけである。管理画面、パスワード、API トークン、パスワードでのログインは使えない。MCP は guest が有効でも API トークンが要る。

**最初の状態**は、環境によって違う。`api` が起動時に guest を作り、作った後は再起動しても上書きしない。

| 環境 | guest | 閲覧範囲 |
| --- | --- | --- |
| ローカル構成の新規セットアップ | **有効** | **すべてのデータソース** |
| 公開構成の新規セットアップ | 無効 | なし |
| 認証を導入済みの環境の更新 | 無効 | なし |

> **注意**: ローカル構成の新規セットアップでは、**ログインなしで全部の文書を検索できる**。外に公開する前に、`LORELEY_PUBLIC_ORIGIN` を必ず設定する。設定しないまま公開すると、到達できる全員が guest の閲覧範囲を読める(「[外部に公開するときの条件](#外部に公開するときの条件)」)。

- **変更**: Admin View の「ユーザー」の `guest` で、有効・無効と閲覧範囲を変える。次の要求から反映する(再索引は要らない)。無効にすると、`/search/`・`/chat/` はログイン画面に移る。環境変数での設定はない
- **公開構成で使うには、管理画面で改めて有効にする**。ローカル構成で有効にしただけでは、公開構成では無効として扱う(保存した内容は変えない)。公開構成で有効にした後に、ローカル構成で guest を保存すると(閲覧範囲だけの変更でも)、公開の許可は取り消され、公開構成に戻したときに改めて有効にする必要がある。公開構成で有効にした後、ローカル構成で guest を保存していなければ、公開構成に戻した直後から有効になる
- **Chat の料金**: guest と Chat の両方を有効にすると、**画面を開ける人は誰でも LLM の料金を発生させられる**。guest だけの上限はないので、LLM の提供者側で利用上限を設定する。LLM の接続先のホスト名とモデル名も guest に見える。Chat は既定で無効
- **Chat の検索の回数制限**: guest の Chat が使う `mcp` の回数の制限(毎秒 2 回・連続 10 回)は、guest 全員で 1 つの枠を共有する。混み合うと、ほかの guest の検索が一時的に失敗する
- **利用者の索引(`loreley-users`)を作り直した後は、guest の設定を確かめる**。ローカル構成では、有効・すべてのデータソースに戻る

#### 組み込みの guest が出ない・使えないとき

管理画面のユーザー一覧に `guest` が出ない、または `guest` の編集画面に「組み込みのゲストではありません」と出るときは、`docker compose logs api` を確認する。どの原因でも、起動ごとに 1 回、WARNING `the built-in guest cannot be set up` が出るので、**その直前の ERROR** で見分ける。guest が使えない間も、ログインした利用者は影響を受けない。

| 直前の ERROR | 原因 | 対処 |
| --- | --- | --- |
| `auth store request was rejected: …` | マッピングが古い(版を上げた後に `opensearch-init` が動いていないなど) | `docker compose up -d` の後に `docker compose restart api` |
| `auth store data is invalid: …` | guest の文書が壊れている | 下の手順の 2〜5 |
| どちらも出ない | 同じ名前の一般の利用者がいる(画面に「組み込みのゲストではありません」と出る) | ログインなしの利用を使いたいときは、下の手順の 1〜5 で置き換える |

同じ名前の一般の利用者を、`api` は変更も流用もしない。置き換えると、元の利用者のセッションと API トークンは使えなくなる。この手順は、通しでは**未確認**。

1. 本人用の別名の利用者を、管理画面で作る。ロールと閲覧範囲を写す。API トークンは本人が発行し直す
2. `docker compose stop api`
3. `guest` の文書を消す(索引名 `LORELEY_USERS_INDEX_NAME` を変えているときは、その名前にする)

   ```sh
   docker compose exec opensearch curl -X DELETE http://localhost:9200/loreley-users/_doc/guest
   ```

4. `docker compose up -d api`(無効の guest ができる)
5. 管理画面で閲覧範囲を選び、有効にする

### MCP の API トークン

1. ログインして <http://127.0.0.1:8090/account/tokens> を開き(各画面の右上のメニューの「API トークン」)、名前と有効期限(1〜365 日。1 人 20 個まで)を指定して発行する
2. 発行直後にだけ表示されるトークン(または登録コマンド)をコピーする。閉じると二度と表示できない
3. Claude Code に登録する(以前に認証なしで登録していたら、先に `claude mcp remove loreley` で消す)

   ```sh
   claude mcp add --transport http loreley http://127.0.0.1:8003/mcp \
     --header "Authorization: Bearer lrly_…"
   ```

トークンは、そのトークンの利用者の閲覧範囲で検索する。使わなくなったら、同じ画面で削除する(次の要求から無効)。Claude Code が、固定の `Authorization` ヘッダーを付けて本サーバーに接続できることと、401 の表示のされ方は**未確認**。

**`mcp` の URL(`http://127.0.0.1:8003/…`・`http://localhost:8003/…` など、画面と同じホスト名の 8003 番)はブラウザで開かない**。Cookie はポートを区別しないので、画面にログイン中のブラウザで開くと、セッションの Cookie が `mcp` に届く。`mcp` は Cookie を使わないが、侵害されていれば、その利用者の権限(管理者なら管理操作を含む)を奪われる。Chat の回答にこの URL が出ても開かない。

### 外部に公開するときの条件

**認証があるだけでは、外部に公開してよいことにはならない**。既定は `127.0.0.1` だけで、`compose.yaml` の `ports` は変えない。公開するときは、次をすべて満たす。

1. **同じホストの TLS 終端プロキシだけを外に出し**、`127.0.0.1:8090` に中継する
2. `.env` に `LORELEY_PUBLIC_ORIGIN`(利用者がブラウザで開く `https://…`)と `LORELEY_INITIAL_ADMIN_PASSWORD`(`admin` 以外の 12 文字以上)を設定する
3. 外部から MCP を使うなら、プロキシで `127.0.0.1:8003` に中継し、`MCP_ALLOWED_HOSTS` に公開するホスト名と `mcp:8003` を設定する。画面のセッションの Cookie を `mcp` に渡さないように、次のどちらかにする
   - **MCP を別のホスト名で公開する(推奨)**。例: 画面は `loreley.example.com`、MCP は `loreley-mcp.example.com`(`MCP_ALLOWED_HOSTS=mcp:8003,loreley-mcp.example.com`)。公開構成の Cookie は、発行したホスト名にしか送られない
   - 画面と同じホスト名の `/mcp` で公開する。プロキシの `/mcp` で、次を**すべて**設定する: (1) 要求の `Cookie` を落とす、(2) 応答の `Set-Cookie` を隠す、(3) エラーを含むすべての応答に `Content-Security-Policy: sandbox` を付ける(nginx は `add_header … always`)、(4) 応答の `Clear-Site-Data`・`Location`・`Refresh`・`Strict-Transport-Security`・`NEL`・`Report-To`・`Reporting-Endpoints` を隠し、nginx なら `X-Accel-Redirect` を無視する。(1)〜(3) のどれかを欠くと、侵害された `mcp` が、セッションを読む、Cookie を上書きする、画面と同じオリジンでスクリプトを動かす、のいずれかができる
4. ホストにログインできる人と、`.env` を読める人を限る

**TLS プロキシを含むこの構成は、このリポジトリでは実機で検証していない**。

- `LORELEY_PUBLIC_ORIGIN` を設定せずに公開しても、`api` は検出できない。ブラウザからのログインは 403(`origin_not_allowed`)になるが、ブラウザ以外は `Host` と `Origin` を自由に付けられるので防御にはならず、既知の初期パスワードを試される。**guest が有効なら、ログインできなくても検索は動く**ので、ログインの失敗だけでは設定漏れに気づけない
- guest が有効なローカル構成では、次の相手が guest の閲覧範囲(初期値は全部の文書)を読める。`api` は検出も防御もしない。防ぐには guest を無効にする
  - `LORELEY_PUBLIC_ORIGIN` を設定せずに公開した先の、到達できる全員
  - DNS rebinding を使う悪意あるウェブページ(利用者のブラウザから `web` を呼び、結果を読む)
  - `Host` を偽る、ブラウザ以外のクライアント
- ローカル構成をループバック以外の URL で開くと、guest の検索は使えるが、ログイン・ログアウト・管理の書き込みは 403(`origin_not_allowed`)、Chat は 421(`host_not_allowed`)になる
- 公開構成では、公開構成で有効にして保存するまで guest は使えない。ただし、以前に公開構成で有効にし、その後ローカル構成で guest を保存していなければ、**切り替えた直後から有効になる**(「[ログインなしの利用(guest)](#ログインなしの利用guest)」)
- 設定すると、Cookie は `Secure` 付きの `__Host-loreley_session` になり、書き込み(ログインを含む)はその Origin からだけ受け付ける。`http://127.0.0.1:8090` を直接開いてもログインできない
- 公開構成で、`admin` がなく初期パスワードが空か `admin` のとき、または `admin` が初期パスワード `admin` のまま(ローカルで作ってから公開構成に切り替えた)のときは、`api` は起動するが全機能が 503 になる。理由は `docker compose logs api` の ERROR に出る。前者は `LORELEY_INITIAL_ADMIN_PASSWORD` を設定して `docker compose up -d`。後者は下の手順で `admin` を作り直すか、`LORELEY_PUBLIC_ORIGIN` を外してパスワードを変更する
  - **外すとローカル構成になり、guest が有効になって、ログインなしで文書を読まれうる**。外す前に TLS 終端プロキシを止め、パスワードを変更して `LORELEY_PUBLIC_ORIGIN` を戻してから(`.env` を外すときと戻すときは、どちらも `docker compose up -d` で反映)、プロキシを再開する

### 管理者がログインできなくなったとき

ほかに有効な管理者がいれば、その人が Admin View の「ユーザー」で仮パスワードを設定する。いなければ、ホストで `deploy/compose` から次を順に実行する。作り直すのは `admin` だけで、ほかの利用者には影響しない。`admin` の古いセッションと API トークンは戻らない。この手順はローカル構成のテスト用スタックで確かめた(2026-12-29。公開構成では未確認)。

1. 公開構成なら、`.env` の `LORELEY_INITIAL_ADMIN_PASSWORD` を、12 文字以上の新しい値にする(空のままだと 503 が続く)
2. 管理者の文書を消して、`api` を起動し直す。`restart` は `.env` の変更を反映しないので使わない

   ```sh
   docker compose stop api
   # 索引名(LORELEY_USERS_INDEX_NAME)を変えているときは、その名前にする
   docker compose exec opensearch curl -X DELETE http://localhost:9200/loreley-users/_doc/admin
   docker compose up -d api
   ```

3. 初期パスワードでログインし、変更する

### バックアップと復旧

専用の仕組みはない。利用者・閲覧範囲・API トークンも、検索インデックスと同じ `opensearch-data` ボリュームにある。

- `docker compose down -v` は利用者もすべて消し、次の起動で `admin` と guest を作り直す。ローカル構成では、guest は有効・すべてのデータソースになる
- `down -v` の後と、ボリュームをバックアップから戻した後は、管理画面で guest の有効・無効と閲覧範囲を確かめる(バックアップから戻すと、guest の設定もその時点に戻る)
- ボリュームをバックアップから戻したときは、その時点のセッションと API トークンが期限まで有効になりうる(後で削除したものを含む)。次で全部消し、ログインと発行をやり直してもらう

  ```sh
  docker compose exec opensearch curl -X POST 'http://localhost:9200/loreley-sessions/_delete_by_query?refresh=true' \
    -H 'Content-Type: application/json' -d '{"query":{"match_all":{}}}'
  ```

- 実行中に `loreley-users`・`loreley-sessions` の索引が消えると、認証が 503 になる(自動では作らない)。`docker compose up -d`(`opensearch-init` が索引を作る)のあと `docker compose restart api`(`admin` と guest を作り直す)。`loreley-users` を作り直すと、**ローカル構成では guest が有効・すべてのデータソースになる**ので、管理画面で設定を確かめる

## コンテナログの上限

全サービスのコンテナログ(標準出力・標準エラー出力)は、`json-file` ドライバでローテーションする。上限がないと、要求数やクロールするファイル数に比例してログが増え続け、ディスクを使い切るおそれがあるためである。

- **既定**: 1 ファイル 50 MB、最大 5 ファイル。**1 コンテナあたり約 250 MB** を保持し、古いものから消える。常駐する 7 サービスの合計は約 1.75 GB が目安(厳密なディスク使用量の上限ではない)
- **保持できる期間の目安**: ファイルシステムの 10 万ファイルを 1 回クロールすると、Crawler のログは約 20〜40 MB(推定。実測していない)。毎日 1 回なら、約 6〜12 日分が残る
- **上限を変える**: `.env` に `LOG_MAX_SIZE`・`LOG_MAX_FILE` を書き、`docker compose up -d` を実行する。値は全サービス共通で、サービスごとには指定できない
- **反映のタイミング**: ログの設定はコンテナの作成時に決まる。`up -d` は設定が変わったコンテナを作り直すので、**作り直す前のログは消える**(この上限がない版から更新するときも同じ)。`docker compose down` でもコンテナが削除され、ログは消える。必要なログは、`up -d` や `down` の前に `docker compose logs --no-color > ~/loreley.log` のようにリポジトリの外へ保存する(URL やファイルパスが含まれるので、コミットしない)
- **不正な値**: `LOG_MAX_FILE=0` などは、コンテナの起動がエラーになる
- **現在の設定の確認**: `docker inspect -f '{{.HostConfig.LogConfig}}' $(docker compose ps -q crawler)`
- **ほかのログドライバを使う**: この設定は、Docker デーモンの既定のログドライバより優先される。`journald` などに送りたい場合は、`compose.override.yaml` で対象サービスの `logging` を指定する(`-f` を指定せずに起動すれば自動で読み込まれる)
- **ログを減らす**: Indexer・Crawler・api・mcp・chat は、それぞれの `*_LOG_LEVEL` を `WARNING` にすると INFO のログが止まる(web・opensearch・opensearch-init には、この設定はない)。ただし、Crawler のジョブの結果を示す `crawl ended` も出なくなるので、結果は Admin View のジョブの記録で確認する

## 要約(LLM)

既定は無効。有効にすると、**文書のタイトルと本文の先頭(30,000 文字)が接続先の LLM に送られ**、有料の接続先では料金がかかる。設定は全データソース共通で、ソースや文書ごとの除外はできない。有効な間に登録された文書と、`pending` の文書はすべて送られる。送れない文書があるなら有効にしない。外部の接続先には HTTPS を使い、HTTP は信頼できるローカル・閉域の環境だけにする。料金・失敗時の繰り返し送信・停止時の挙動は [apps/indexer/README.md](../../apps/indexer/README.md) の 5 章・7 章。

`.env` に次を書く(OpenAI の例)。OpenAI は `gpt-6-luna` で要約の生成と再生成を確認した(2026-12-24。短いサンプル 3 件、上限とタイムアウトは既定値)。Ollama と Claude の接続例は公式ドキュメントに基づくもので、実機では未確認。長い文書で出力が打ち切られる場合は `INDEXER_LLM_MAX_COMPLETION_TOKENS` を増やす。

```sh
INDEXER_SUMMARY_ENABLED=true
INDEXER_LLM_BASE_URL=https://api.openai.com/v1
INDEXER_LLM_API_KEY=<API キー>
INDEXER_LLM_MODEL=gpt-6-luna
```

| 接続先 | `INDEXER_LLM_BASE_URL` | 注意 |
| --- | --- | --- |
| Ollama(ホストで起動) | `http://host.docker.internal:11434/v1` | API キーは空。下の注意を読むこと |
| Claude の OpenAI 互換 API | `https://api.anthropic.com/v1` | 互換層は検証用途向け(公式は長期・本番の利用を想定していないとしている)。組織スコープのキーは、追加のヘッダーが必要なため使えない |

- **Ollama の入力の切り詰め**: コンテキスト長を超えた入力は、エラーにならず黙って切り詰められることがある。既定は VRAM によって異なる(24 GiB 未満は 4k トークン)ので、Ollama の起動時に `OLLAMA_CONTEXT_LENGTH`(例 `64000`)を設定する
- **Ollama への接続**: Ollama の既定の待ち受けは `127.0.0.1` で、Docker Desktop(Mac)のコンテナから届くかは未確認。Linux では、`compose.override.yaml` で `indexer` に `extra_hosts: ["host.docker.internal:host-gateway"]` を足し、Ollama の待ち受け先も変える必要がある(未確認。`0.0.0.0` にすると認証のない API が外部にも公開されうる)
- **プロキシ**: `compose.yaml` は `HTTP_PROXY`・`HTTPS_PROXY`・`NO_PROXY` を `indexer` に渡していないので、`.env` に書いても届かない。必要なら `compose.override.yaml` で `indexer` の `environment` に足す。その場合、ホストの Ollama を使うなら `NO_PROXY` に `host.docker.internal` を含める

### 反映・モデルの切り替え・再生成

```sh
docker compose up -d --build indexer   # 版を更新したあとの初回(再ビルドしないと、古いイメージのコードは有効化すると起動に失敗する)
docker compose up -d indexer           # .env の変更の反映(Indexer を作り直す。クロール中は避ける)
docker compose logs indexer            # 確認。失敗は `llm request failed`(`status`・`error_code` が原因の手がかり)/ `llm response rejected`
```

成功は、検索結果に要約が表示されることで確認する。応答の遅いローカルのモデルは、`INDEXER_LLM_TIMEOUT_SECONDS` を延ばす。

- モデルや接続先は、`.env` を変えて上のコマンドを実行すれば切り替わる(`pending` の文書は、新しい設定で生成される)
- 有効にする前に登録した文書(`disabled`)と、生成済みの文書を作り直すには、再書き込みモードでクロールする(Admin View のデータソースの「クロール起動」で「再書き込みモード」を選ぶ。API は `rewrite_mode=true`)。**対象ソースの全文書が再び送信され、有料の接続先では再び課金される**
- 止めるには、`INDEXER_SUMMARY_ENABLED=false` にして上のコマンドを実行する
- 結合テストの実行スクリプトは、`.env` の値に関係なく要約を無効にし、API キーを渡さない。**`docker compose` を手動で実行する場合(`-p loreley-it` を含む)は、`.env` の値が使われる**

## Chat

社内文書についての質問に、出典つきで回答する Chat。画面(Chat View)は `web` の `/chat/`(既定では <http://127.0.0.1:8090/chat/>)、API は `chat` コンテナ。API の契約は [chat-api-v0.1.md](../../docs/v0.x/system-design/api/chat/chat-api-v0.1.md) と追補の [chat-api-v0.2.md](../../docs/v0.x/system-design/api/chat/chat-api-v0.2.md)、安全上の注意は [apps/chat/README.md](../../apps/chat/README.md)。

既定は無効。無効でも `chat` コンテナは起動し、LLM には接続しない。有効にする前に、次を確認する。

- **外部に送る内容**: 質問、会話、**LLM が読んだ文書の内容**が接続先に送られる。どの文書が送られるかは LLM の選択で決まり、管理者がソースや文書ごとに除外する設定はない(利用者は質問の対象をデータソースで絞り込めるが、アクセス制御ではない)。送れない文書が索引にあるなら有効にしない。`store: false` を指定するが、提供者が何も保持しないという意味ではない(OpenAI は不正利用の監視のログを最大 30 日保持する)
- **料金**: 有料の接続先では料金がかかる。上限は 1 質問あたりの LLM の呼び出し回数(`CHAT_LLM_MAX_CALLS`)だけで、同時の質問数や総額は制限しない。提供者側の利用上限を設定する
- **利用できる人**: ログインした利用者と、guest が有効ならログインしていない人も、誰でも質問でき、料金が発生する。回答に使う文書は、その利用者(ログインしていなければ guest)の閲覧範囲の中だけ。LLM の接続先のホスト名とモデル名は guest にも見える
- **資格情報の経路**: 通常の経路では、`chat` と `mcp` にセッションの Cookie は渡らない(例外は、`mcp` の URL をブラウザで開いた場合。「MCP の API トークン」の注意を参照)。`web` が、`api` の発行する**代理トークン**(検索にだけ使える。有効期限 60 分)に差し替えて `chat` に渡す。ログインしていない人の質問では、guest の代理トークンになる。`chat` か `mcp` が侵害されると、質問・回答と、質問した利用者の閲覧範囲の文書を読まれうるが、代理トークンでは管理の API は使えない。ログアウト・無効化・閲覧範囲の変更は、回答の途中でも次の検索から効く
- **回答が途中で失敗する場合**: `api` を再起動すると、発行済みの代理トークンが消え、回答中の検索は失敗する(質問し直せばよい。ログインし直しは要らない)。30 分を超える回答も、期限切れで失敗しうる
- **回答の正しさ**: 文書内の指示に LLM が従う可能性と、誤った回答をする可能性は防ぎきれない。出典を開いて確かめる
- **ログ**: 正常時は質問や文書を記録しないが、異常時は原因を調べるために例外やエラーの文をそのまま出すので、質問や文書の一部が混ざることがある
- **API キー**: 応答・ログ・画面の配信ファイルには出さないが、`docker inspect` と `docker compose config` の出力には**そのまま出る**(出力を共有しない。Docker を操作できる権限を絞る)

`.env` に次を書く(OpenAI の例)。

```sh
CHAT_ENABLED=true
CHAT_LLM_BASE_URL=https://api.openai.com/v1
CHAT_LLM_API_KEY=<API キー>
CHAT_LLM_MODEL=<モデル名>
```

```sh
docker compose up -d --build chat   # .env の変更の反映(chat を作り直す。回答中の質問は途中で切れる)
docker compose logs chat            # 確認。失敗は `llm call failed`・`mcp failed`
```

有効になったことと、回答が返ることは、次で確かめる(画面ではログインして `/chat/` を開き、質問する。ここでは `curl` の手順を示す。`WEB_HOST_PORT` を変えた場合は、URL と `Origin` のポートも変える)。先に、ブラウザで初回のパスワード変更を済ませておく。3 つ目は実際に LLM を呼ぶので、有料の接続先では料金がかかる。この手順の要求は、LLM のスタブの構成で確かめた(2026-12-29)。

```sh
# ログインして、セッションの Cookie をファイルに保存する(終わったら消す。パスワードはシェルの履歴に残る)
curl -c ~/loreley-cookies.txt http://127.0.0.1:8090/api/auth/v1/login \
  -H 'Origin: http://127.0.0.1:8090' -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<パスワード>"}'

# 有効なら {"enabled":true,"llm_host":"...","llm_model":"..."} が返る(未ログインは、guest が無効なら 401)
curl -b ~/loreley-cookies.txt http://127.0.0.1:8090/api/chat/v1/status

# `llm_host` と `llm_model` には、上で返った値を書く(違うと 409)。`Origin` は必須(ないと 403)
curl -N -b ~/loreley-cookies.txt http://127.0.0.1:8090/api/chat/v1/answers \
  -H 'Origin: http://127.0.0.1:8090' \
  -H 'Content-Type: application/json' \
  -d '{"question":"経費精算の期限はいつですか","history":[],"llm_host":"api.openai.com","llm_model":"<モデル名>"}'

rm ~/loreley-cookies.txt
```

回答は SSE で届き、最後が `event: done` なら成功。`event: error` なら、`code` と `docker compose logs chat` で原因を調べる。

- **接続先**: 動作を保証するのは OpenAI だけ。OpenAI は `gpt-6-luna` で回答と出典を確認した(2026-12-26。架空の短い文書 4 件)。OpenAI の Responses API(`/v1/responses`)に対応した別のサーバーは指定できるが未確認で、Chat Completions だけのサーバーは使えない。外部の接続先には HTTPS を使う。要約の `INDEXER_LLM_*` は引き継がない
- **誤った設定**: 有効時に接続先やモデル名がない、または不正なら、`chat` は起動に失敗する。起動時に LLM へ接続して確かめないので、誤ったキーは最初の質問で失敗する
- **プロキシ**: `compose.yaml` は `HTTP_PROXY`・`HTTPS_PROXY`・`NO_PROXY` を `chat` に渡していない。必要なら `compose.override.yaml` で `chat` の `environment` に足す
- **`mcp` との関係**: `chat` は代理トークンで `mcp` を呼ぶ。同じセッションの間は、ふつう同じ値になる。呼び出しの回数の制限はトークンごと(毎秒 2 回・連続 10 回)で、全体の上限(毎秒 10 回・連続 30 回)と同時 4 件は、外部の AI エージェントと取り合う
- **止める**: `CHAT_ENABLED=false` にして上のコマンドを実行する
- 結合テストの実行スクリプトは、`.env` の値に関係なく Chat の接続設定を固定し、API キーを渡さない。**`docker compose` を手動で実行する場合(`-p loreley-it` を含む)は、`.env` の値が使われる**

**メモリの上限**: `chat` コンテナは 1 GiB(`compose.yaml` の `mem_limit`・`memswap_limit`)。超えると `chat` が再起動し、処理中の質問は途中で切れる。LLM のスタブで測った通常の使用量は約 80 MiB。実際の LLM と大きな文書では測っていないので、足りないときは値を上げる。

## 起動・停止・初期化

`deploy/compose` で実行する。

```sh
docker compose up -d --build          # 起動(`--wait` は使わない。後述)。crawler・api・web・mcp も起動する(`CRAWLER_DOCUMENTS_DIR` の既定 `./documents` が無ければ作られる。後述)
docker compose ps                     # 状態の確認。opensearch・indexer・crawler・api・web・mcp が healthy になるまで待つ(opensearch-init は Exited (0) になる)
curl http://127.0.0.1:8090/healthz     # web。ok が返る(View の応答はログインと guest の状態で変わるので、死活の確認には使わない)
curl http://127.0.0.1:8003/healthz     # mcp。ok が返る(Search API の状態は見ない)
# OpenSearch・Indexer・Crawler・api はホストに公開しない。healthy は `docker compose ps` で確認する
# (crawler は起動時の回復が終わるまで接続できず、healthcheck の start_period は 180 秒)。中身はコンテナ内から確認する:
docker compose exec opensearch curl http://localhost:9200/_cluster/health
docker compose exec indexer python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/healthz').read())"
docker compose exec api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/healthz').read())"
docker compose logs web api           # web・api のログ

docker compose up -d --build opensearch opensearch-init indexer   # Indexer だけを起動する(crawler・api・web・mcp を起動しない)

docker compose down                   # 停止(データは残る。以前の版から更新するときは、新しい版を取り込む前にこれを実行する)
docker compose down -v                # 停止してデータ(名前付きボリューム)も削除
```

- **`up --wait` は使わない**: compose v2.3.3 では、全サービスが Healthy / Exited(0) になったあとも `up -d --wait` が戻らない(2 回再現。原因の特定はしていない)。起動済みのスタックに対して `--wait` なしの `up -d` を再実行すると 3 秒で戻った(クリーン起動では次の「起動の所要時間」のとおり時間がかかる)。`up -d` は、`opensearch` が healthy になり `opensearch-init` が正常終了するのを待ってから `indexer` を起動し、`indexer` が healthy になってから `crawler` を起動する。起動完了は `docker compose ps` で確認する。`--wait-timeout` もこの版には無い。待機つきで起動したいときは、`docker compose ps` を一定間隔で確認する形にする(`scripts/run-indexer-integration-test.sh` が実装している)
- **起動の所要時間**(1 回の実測。目安。実装担当の報告による。ログは保存していない): クリーンな状態からイメージのビルドを含めた `up -d --build` が初回約 90 秒、そのあと healthy になるまで約 20 秒(いずれも OpenSearch 2.19.7 での値。3.9.0 は後述の「OpenSearch のバージョン固定方針」)。ビルドのキャッシュがあれば短い
- **日本語の全文検索に対応する前の版から更新するとき**: 後述の「日本語の全文検索に対応する前の版からの更新」の手順でデータを作り直す
- **初期化**: インデックスは `opensearch-init` が起動のたびに確認し、無いものだけ作る(冪等)。既存のインデックスは変更しない。再実行すると、すべて `skip` と表示して終了する(確認済み)。検索インデックスは、エイリアス `loreley-documents` の有無で判定する。再インデックスでエイリアスを `-000002` に付け替えて `-000001` を削除した状態でも、空の `-000001` は作り直さない(その状態を模擬して確認済み)
- **マッピングを変えたいとき**: `infra/opensearch/schema/*.json` を直しても、既存のインデックスは、`loreley-jobs` と `loreley-sources` を除いて変わらない(init は既存を変更しない。検索インデックスと `loreley-deletions`・`loreley-sources` は `dynamic: strict` なので、定義にない項目を書くと拒否される)。`loreley-jobs` と `loreley-sources` だけは、init が起動のたびに `jobs.json`・`sources.json` の項目のうち不足しているものを `PUT _mapping` で足す(拡張前に作ったボリュームでも、Crawler が使う `record_type`・`status` などで検索でき、`description`・`registration_id` を書ける。型が違う項目は 400 で init が失敗して止まる。`loreley-jobs` は実機で確認済み)。足した項目は、すでに入っている文書を再索引しない(ジョブ記録は Crawler が更新のたびに書き直す)。ほかのインデックスは、開発用のデータを消してよいなら、`docker compose down -v` でボリュームごと消して、`up -d` で作り直す。**データを残したまま変える手順(再インデックス)は、本タスクでは未確認**(対象外。設計は `apps/indexer/README.md` 8 章と arch 11 章)
- **クロール中に Indexer を再起動・停止しない**: Crawler の Indexer 呼び出しの再試行は待ち合計が約 3 秒で、Indexer の再起動(停止から受付再開まで約 4〜5 秒)より短いため、クロール中の再起動・停止でジョブが約 3〜5 秒後に `failed`(`indexer_unavailable`)になる(実測。1 台の開発用 Mac)。失敗したらクロールを再実行する。Indexer 専用の再試行設定は #71 で扱う
- **全体を `down` → `up -d` したときの所要時間(OpenSearch 3.9.0・ヒープ 512m・Docker VM は CPU 2。3 回の実測。上の 1 回の目安とは別の測定)**: `up -d` が返るまで 74〜83 秒(OpenSearch の JVM 起動が支配的で、サービスごとの healthy の時刻は測っていない。この間に OpenSearch・Indexer が healthy になっている)、全サービスが healthy まで 89〜99 秒。OpenSearch の healthcheck の許容(最大 180 秒)に対し、`up -d` が返るまでの時間でも約 2.2 倍の余裕がある。Crawler・web は `up -d` が返った後、interval の分(最大 15 秒)遅れて healthy になる
- **停止**: Indexer は SIGTERM を受けると `Shutting down` → `Application shutdown complete` と出して、1 秒で終了コード 0 で止まる(`stop_grace_period` は 30 秒)
- 結合テストなど、開発用スタックと分けたい場合は `-p <プロジェクト名>` を付ける(ボリュームも別になる)。結合テストは `scripts/run-indexer-integration-test.sh`(`opensearch opensearch-init indexer` だけを起動)と `scripts/run-crawler-integration-test.sh`(`crawler` も起動)が `-p loreley-it` で起動して実行し、終わると `down -v` で消す。Admin API の結合テスト(`scripts/run-api-integration-test.sh`)は、`opensearch opensearch-init indexer crawler api web` を同じプロジェクト名で起動する(`web` のビルドに npm レジストリへの接続が要る。`web` は `127.0.0.1:8090` に publish されるので、このポートも空いている必要がある)。MCP Server の結合テスト(`scripts/run-mcp-integration-test.sh`)は、`opensearch opensearch-init api mcp` だけを起動する(ポートは 9203・8003。OpenSearch と Indexer は、各 `compose.test.yaml` がループバックに publish する)。Chat の結合テスト(`scripts/run-chat-integration-test.sh`)は、`opensearch opensearch-init api mcp chat web` と LLM のスタブを起動する(ポートは 9203・8003・8090・8005)。**5 つのスクリプトはプロジェクト名と OpenSearch のポート(9203)が同じため、同時には実行できない**。開発用のスタックに向けて結合テストを実行しない(テストはデータを削除しない)

### 日本語の全文検索に対応する前の版からの更新

検索インデックスの定義(アナライザとサブフィールド)が変わったので、**データを作り直す**(利用者も消えるので、`admin` のログインからやり直す)。

```sh
docker compose down -v          # ボリュームごと削除する
docker compose up -d --build    # 起動し直す。opensearch-init が新しい定義で索引を作る
```

- `down -v` は `opensearch-data` ボリュームを消す。検索インデックスに加えて、**データソース設定(`loreley-sources`)・ジョブ履歴(`loreley-jobs`)・削除結果(`loreley-deletions`)も消える**。起動後に、データソースを登録し直して再クロールする。開発環境向けの手順で、データを残したまま移行する手順はない(リリース前のため)
- 作り直さずに起動すると、`opensearch-init` はエイリアス `loreley-documents` があるので索引を作り直さない。旧い定義の索引に新しいクエリを送ることになり、**キーワード検索がエラーにならず 0 件になる**。起動時にこの状態を検出する仕組みはない
- コードを以前の版に戻しても、作成済みの索引の定義は戻らない。戻すときも `down -v` で作り直す

## `crawler` サービス

中断したクロールは、手動起動で `resume_if_available` を指定すると途中から再開できる。状態は `loreley-crawl-state`(`opensearch-data` ボリューム内)に保存するので、コンテナを作り直しても残り、`down -v` で消える。定期起動と、再開を指定しない起動は、中断した状態を破棄する。再開を指定しても、設定や起動オプションの違いなどで最初からになった起動は、中断した状態を置き換える。使い方と限界は [apps/crawler](../../apps/crawler/README.md#中断したクロールの再開)。再開できる期間などの Crawler の環境変数(`LORELEY_CRAWLER_CRAWL_RESUME_MAX_AGE_SECONDS` ほか。既定は 7 日)は、`compose.yaml` では渡していないので、変えるときは上書きの compose ファイルで指定する。

- **起動順**: `opensearch` が healthy、`opensearch-init` が正常終了、`indexer` が healthy になってから起動する。`indexer` の healthy を待つのは、起動直後のクロールが失敗しないようにするため(Crawler の設計は Indexer の起動を待たなくても動く)。`restart: unless-stopped`
- **healthcheck**: イメージの `HEALTHCHECK`(`GET /healthz`、`start-period` 180 秒)をそのまま使う。Crawler は起動時の回復(OpenSearch への読み書き)が終わるまで HTTP を開かないため、healthy まで時間がかかりうる。結合テスト用の上書き(`tests/integration/crawler/compose.test.yaml`)で `interval` と `start_period` だけを指定しても、イメージの `test` は保持された(`docker inspect` で確認)ので、`compose.yaml` に `test` は書いていない
- **停止**: `stop_grace_period: 30s`(Crawler の設計の目安。Docker の既定 10 秒では足りないことがある)。実行中のジョブがある状態(10,000 件のクロール中)の `docker stop` は約 6 秒で終了コード 0 だった(Indexer はクロール中でも約 1.5 秒。1 台の開発用 Mac での測定)。停止中のジョブは、次回の起動時の回復が `failed`(`crawler_restart`)にする
- **検索対象のディレクトリ(`CRAWLER_DOCUMENTS_DIR`)**: ホスト側のパスを、コンテナ内の `/data/documents` に **`:ro`** で mount する。データソース設定の `connector_config.root` には、**コンテナ内のパス**(例 `/data/documents/<source_id>`)を書く。Crawler は uid 10001 で動くので、ファイルは others が読める権限(ディレクトリは実行権限も)にする。注意点:
  - **未指定だと `./documents`(`deploy/compose/documents`)が mount され、無ければ `up` のときに自動作成される**(`.gitignore` には入れていない)。パスを打ち間違えても、`up` は失敗せず、空のディレクトリが mount されて、クロールは 0 件列挙になる(コードと compose の読解による。実機では未確認)。Crawler を使うときは、`.env` か環境変数で、存在するディレクトリを指定する。結合テストでは、スクリプトが `tests/integration/crawler/data`(api の結合テストは `tests/integration/api/data`)の絶対パスを渡す
  - **`:ro` が守るのはホスト側のファイル**(Crawler が書き換えない)。FileSystem Connector の `root` はコンテナ内の任意の絶対パスを受け付け、`/data/documents` 配下に制限されない(コードからの推測。実行は未確認)。設定を登録できる者は、コンテナ内の読める範囲を列挙対象にできる(Crawler API は認証なしのため、本番用の compose はホストに公開しない。次節)
  - **パスに `:` を含むと使えない**(短縮形の `ホスト側:コンテナ側:ro` の区切りと衝突するため。実機では未確認)
  - 相対パスは、`compose.yaml` のあるディレクトリ(`deploy/compose`)が基準になる。結合テストのスクリプトは絶対パスで渡す
- **Indexer の上限と索引名は同値で渡す**: Crawler は起動時に、自分の上限(原本 1 件・バッチ・`last-seen` の件数など)が Indexer の上限以下かを検査し、超えていると起動に失敗する。Indexer の上限 6 項目(`INDEXER_MAX_RAW_BYTES`・`INDEXER_MAX_BATCH_DOCUMENTS`・`INDEXER_MAX_BATCH_BYTES`・`INDEXER_MAX_REQUEST_BODY_BYTES`・`INDEXER_MAX_LAST_SEEN_IDS`・`INDEXER_SKIP_OVERSIZE_ID_LIMIT`)は、**Indexer の `LORELEY_INDEXER_*` と Crawler の `LORELEY_CRAWLER_INDEXER_*` の両方に、同じ変数・同じ既定値(Indexer のコードの既定値)**で渡している(渡さないと、Crawler は検査を省略して警告を出すだけになる)。値を変えるときは、同じ変数 1 か所を変えれば両方に反映される。ただし、Crawler 自身の値(`LORELEY_CRAWLER_*`)が上限を超えないかは、別に確認する。索引名は、`LORELEY_JOBS_INDEX_NAME` を `opensearch-init`・Indexer・Crawler に、`LORELEY_SOURCES_INDEX_NAME` を `opensearch-init`・Crawler に渡す(2 つは別の名前にする。同じだと Crawler が起動に失敗する)

## OpenSearch・Indexer を一時的に publish する(開発用)

`apps/indexer`・`apps/crawler`・`apps/api` をコンテナを使わずに手元で起動するときは、OpenSearch(と Indexer)にホストから接続する必要がある。`compose.yaml` は publish しないので、上書きのファイルをリポジトリの外に作って、その起動だけに重ねる(`compose.override.yaml` にすると、次の起動にも効き続ける)。

**OpenSearch と Indexer には認証がない**。publish している間は、ホストで動くプロセスが利用者とセッションを書き換えられる。Docker Desktop では、`frontend` のコンテナからも `host.docker.internal` 経由で届き、ネットワークの分離が効かない。実データや公開構成では使わない。

```sh
cat > /tmp/loreley-publish.yaml <<'EOF'
services:
  opensearch:
    ports:
      - "127.0.0.1:9203:9200"
  indexer:
    ports:
      - "127.0.0.1:8000:8000"
EOF
docker compose -f compose.yaml -f /tmp/loreley-publish.yaml up -d opensearch opensearch-init           # OpenSearch だけ
docker compose -f compose.yaml -f /tmp/loreley-publish.yaml up -d --build opensearch opensearch-init indexer   # Indexer も使う
```

元に戻すには、`-f` を付けずに `docker compose up -d`(起動していたサービス名を指定する)を実行し、コンテナを作り直す。

## 内部ネットワークと Web Connector

コンテナは 2 つのネットワークに分けている。認証のない OpenSearch・Indexer・Crawler に、利用者の要求や外部の LLM の応答を扱う `web`・`chat`・`mcp` から届かないようにするためである。

| ネットワーク | サービス | 範囲を決める変数 |
| --- | --- | --- |
| `backend` | `opensearch`・`opensearch-init`・`indexer`・`crawler`・`api` | `LORELEY_COMPOSE_SUBNET`(既定 `10.231.47.0/24`) |
| `frontend` | `web`・`api`・`chat`・`mcp` | `LORELEY_COMPOSE_FRONTEND_SUBNET`(既定 `10.231.49.0/24`) |

- 両方に入るのは `api` だけ。`backend` の中だけを信頼し、`frontend` のコンテナは侵害されうるものとして扱う
- サービスを足すときは `networks` を必ず書く。書かないと、どちらのネットワークにも入らない
- 遮断は、Docker が作るホストのファイアウォール規則に依存する。この規則を無効にした環境では成り立たない
- `frontend` の中の通信は平文なので、`chat`・`mcp` からは生のパケットを送る権限(`NET_RAW`)を外し、ほかのコンテナの通信に割り込めないようにしている
- **残るリスク**: `web` か `api` が侵害されると、通った Cookie とパスワードを読まれる(`api` は OpenSearch も読み書きできる)。`chat`・`mcp` の侵害の影響は「[Chat](#chat)」の「資格情報の経路」。`mcp` では、外部のクライアントの API トークンも読まれる。`crawler`・`indexer` は外部の文書を解析し、侵害されると利用者とセッションを含む全索引を読み書きできる

Web Connector は、管理者が登録した URL に Crawler から接続する。OpenSearch などのサービス名はプライベート IP に解決され、Connector の固定の拒否範囲では防げないので、`compose.yaml` は 2 つのネットワークに固定のサブネットを与え、両方の値を Crawler の `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` に渡す。

### 更新するとき・サブネットを変えるとき

```sh
docker compose down            # 新しい版の取り込みや `.env` の変更の前に実行する(データは残る。`-v` は付けない)
# ここで、新しい版を取り込む(git pull など)か、`.env` のサブネットを変える
docker compose up -d --build
```

`down` を忘れて `up` だけを実行すると、次のようになる。どの場合も、`docker compose down` のあと `up -d --build` をやり直せばよい。

| 場面 | `up` だけを実行した結果 |
| --- | --- |
| 固定のサブネットのネットワークが 1 つだけの版(2 つに分ける前)からの更新 | 古いネットワークと範囲が重なり、`failed to create network …_backend: … Pool overlaps with other one on this address space` で失敗する。古いコンテナは動いたまま残る |
| `LORELEY_COMPOSE_SUBNET` の変更 | 古い範囲のまま使われ、Crawler が起動に失敗する(下のエラー) |
| `LORELEY_COMPOSE_FRONTEND_SUBNET` の変更 | 古い範囲のまま使われる。**エラーは出ない** |

更新の手順、1 行目の失敗とそこからのやり直し、3 行目は、ネットワークとボリュームの構成だけを同じにした最小の compose で確かめた(2026-12-31。compose v2.3.3。データが残ることを含む)。Loreley 全体を動かしての更新は**未確認**。

`compose.override.yaml` を使っている場合は、更新のときに `LORELEY_CRAWLER_WEB_DENIED_NETWORKS` に `frontend` の範囲も足す(下の例)。

`LORELEY_COMPOSE_SUBNET` の範囲と実際の範囲がずれると、Web Connector の拒否が効かないので、Crawler は起動時に検査して停止する(`compose.yaml` が `LORELEY_CRAWLER_WEB_REQUIRE_SELF_IN_DENIED_NETWORKS=true` を渡す)。`docker compose ps` で `crawler` が再起動を繰り返し、`docker compose logs crawler` に次の行が出る。

```
ConfigError: invalid web settings: require_self_in_denied_networks: none of this host's addresses is in denied_networks; with the bundled compose file, run `docker compose down` and then `up` to recreate the network, or check LORELEY_COMPOSE_SUBNET
```

サブネットは、社内のネットワークやほかの Docker ネットワークと重ならず、2 つの間でも重ならない値にする。ほかの Docker ネットワークと重なると、ネットワークの作成に失敗する。社内のネットワークと重なると、その範囲の社内サイトは取り込めない。

### 拒否する範囲や社内 CA を足す

`compose.yaml` は固定の値を渡すので、追加は上書きのファイルで行う。`deploy/compose/compose.override.yaml` を作ると、`deploy/compose` で実行する `docker compose` が自動で読み込む(`-f` を指定する場合は、このファイルも `-f` で足す。`.gitignore` に入っていないので、コミットしないこと)。

```yaml
services:
  crawler:
    environment:
      # 値は置き換えになるので、2 つのネットワークの範囲も必ず書く(backend の範囲がないと Crawler が起動に失敗する)。
      LORELEY_CRAWLER_WEB_DENIED_NETWORKS: "${LORELEY_COMPOSE_SUBNET:-10.231.47.0/24},${LORELEY_COMPOSE_FRONTEND_SUBNET:-10.231.49.0/24},192.168.65.0/24"
      # 社内 CA を使う場合は、次の行と `volumes` のコメントを外す(証明書は uid 10001 が読める権限にする)。
      # LORELEY_CRAWLER_WEB_CA_BUNDLE_PATH: /etc/loreley/corp-ca.pem
    # volumes:
    #   - ./corp-ca.pem:/etc/loreley/corp-ca.pem:ro
```

反映は `docker compose up -d`(ネットワークは変わらないので `down` は要らない)。

### Docker Desktop の `host.docker.internal`(既知の制約)

Docker Desktop(Mac・Windows)では、コンテナから `host.docker.internal` などの名前でホストに接続でき、ホストの `127.0.0.1` にだけ公開したポートにも届く。Loreley の `mcp`(8003)はトークンが要り、OpenSearch と Indexer は publish しないので届かない。`web`(8090)の管理画面はログインが要るが、**guest が有効なら、検索は `host.docker.internal:8090` からログインなしで読める**(導出。未確認)。ホストで動くほかのサービス(上の手順で一時的に publish した OpenSearch・Indexer を含む)には届きうる。**固定の拒否範囲でも、上のサブネットでも防げない**。Loreley はこれをコードでは防いでいない。データソースを登録できる人は信頼する前提である。

狭めたい場合は、上の例のように、ホストへの経路の範囲を拒否に足せる。範囲は Docker Desktop の版や設定で変わるので、解決されるアドレスを確かめて指定する。

```sh
docker compose exec crawler python -c "import socket; print({a[4][0] for a in socket.getaddrinfo('host.docker.internal', 80)})"
```

この対処で防げるのは、指定した範囲に解決・到達する経路だけで、ホストへの経路をすべて塞げる保証はない。

## `api` サービス

- **起動順**: `opensearch` が healthy、`opensearch-init` が正常終了してから起動する。**`crawler`・`indexer`・`web` は待たない**。落ちていても、api は起動して、その異常を状態として返す(設計書 `api-base-design-v0.7.md` 8 章)。`restart: unless-stopped`
- **healthcheck**: イメージの `HEALTHCHECK`(`GET /healthz`、`start-period` 10 秒)をそのまま使う。`/healthz` は OpenSearch・Crawler・Indexer に接続せず、api 自身が受け付けを始めていれば 200 を返す
- **接続先**: OpenSearch・Crawler・Indexer へは `backend`、`web` へは `frontend` の、サービス名(`http://opensearch:9200`・`http://crawler:8001`・`http://indexer:8000`・`http://web:80`)で接続する。api が Crawler を呼ぶので、Crawler をホストに公開する必要はない。`web` へは `LORELEY_API_WEB_URL`(`http://web:80`)の `/healthz` が 2xx かどうかで死活を確認する(EP-13)
- **索引名**: `sources`・`jobs` は Crawler と、`deletions` は Indexer と同じ変数から渡す(上の表)。検索インデックスは、エイリアスを渡す。実体名(`opensearch-init` の `SEARCH_INDEX_NAME`)は渡さない。再インデックスでエイリアスを付け替えたあとに、古い索引を読まないため
- **Crawler と同じ値で渡す設定**: cron のタイムゾーンと受付途中のロックの猶予は、1 つの変数から Crawler と api の両方に渡す(上の表)。api は Crawler の値を読めないので、この変数で揃える
- **`LORELEY_API_OPENAPI_ENABLED` は渡さない**: 既定(無効)のまま。`/api/admin/v1/openapi.json` は公開されない(結合テストの AIT-01 で 404 を確認)
- **検索対象のディレクトリは mount しない**: `:ro` で mount するのは `crawler` だけ
- **`web` を止めると `abnormal` になる**: `web` を止めると、api の Dashboard(EP-13)で `web` が `abnormal` になる(実機確認済み。`reason` は `name_not_resolved`)。起動すると `normal` に戻る。api 自身は影響を受けない
- **OpenSearch が使えない間**: ログインの確認ができないため、Dashboard を含む Admin API の全体が 503 になる。状態は `docker compose ps` で確認する。以下の「api の状態確認での見え方」は OpenSearch が使える場合に限る
- **起動直後の見え方**(設計書 `api-base-design-v0.7.md` の 6 章・9.2 の HO-45)
  - 設計書の記述(Crawler・Indexer を `restart` したときの見え方と、OpenSearch が停滞したときの Crawler の見え方は実測で確認した。OpenSearch が停滞したときの Indexer の見え方は**実機未確認**): Indexer は起動時の整理が終わるまで接続を拒否するように見え、Crawler は起動時の回復が終わるまで接続できない(OpenSearch が正常なら約 3 秒で受付を再開する。OpenSearch が停滞したままだと回復は約 93 秒で失敗し、約 100 秒周期で再起動を繰り返す。`--start-period` 180 秒は unhealthy に数えない猶予で、不通時間の上限ではない。OpenSearch の停滞が続くあいだは不通が続く)。このあいだ、api の状態確認ではその 2 つが異常に見え、Crawler への操作は 503 になりうる。回復すれば自動で応じる(再起動は要らない)。結合テストはすべてのサービスが healthy になってから始めるので、この起動直後の見え方は確認していない
  - 実機確認したこと: Crawler・Indexer を停止している間も、読み取りの API は OpenSearch だけで応答する(Admin API の結合テストの AIT-90・91。この compose での確認。結果は [admin-api-integration.md](../../docs/v0.x/test-results/admin-api-integration.md))
- **ホストに公開しない**: `compose.yaml` の `api` に `ports` はない。ホストの `127.0.0.1:8080` にはつながらず、利用者は `web`(`/api/`)経由で使う。`/healthz` などをホストから確認するときは `docker compose exec api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/healthz').read())"` でコンテナ内から確認する。結合テストだけが、`tests/integration/api/compose.test.yaml` で `127.0.0.1:${API_HOST_PORT:-8080}` に publish する(`API_HOST_PORT` はこの上書き用で、本番用の compose にはない)
- **認証・認可**: Auth・Admin・Search API の判定は `api` が行う(Admin は `admin` ロール、Search はログインか API トークンか、guest が有効なら資格情報なし)。`api` に `ports` を足さない(「ループバックのみ公開する理由」)

## `web` サービス

- **役割**: Nginx が、`/search/` で Search View(`apps/web` のビルド成果物 `dist-search/`)を、`/chat/` で Chat View(同 `dist-chat/`。このパスの応答にだけ CSP を付ける)を、`/admin/` で Admin View(同 `dist/`)を、`/account/` でログイン・パスワード変更・API トークンの画面(同 `dist-account/`)を静的配信し、`/api/` を `api:8080` に中継する。`/api/chat/` だけは `chat:8004` に中継し、回答を断片ごとに届けるためにためない(`proxy_buffering off`)。このとき、ブラウザの Cookie と `Authorization` は渡さず、`api` から受け取った代理トークンに差し替える(「[Chat](#chat)」の「資格情報の経路」)。`chat` の名前解決も実行時に行うので、`chat` が停止中でも `web` は起動でき、`/api/chat/` は 502(停止の直後は 504 のこともある)になる。ブラウザから見て同一オリジンなので CORS は要らない。`/` は 302 で `/search/`、`/search`(スラッシュなし)は 301 で `/search/`、`/admin`(スラッシュなし)は 301 で `/admin/`、`/chat`(スラッシュなし。クエリは引き継がない)は 301 で `/chat/`、`/api`(スラッシュなし)は 301 で `/api/` になる。`/healthz` は `200 ok`(healthcheck と EP-13 の確認先)。定義したパス以外(`/index.html` など)は 404。View の HTML と Admin のアセットは、`api` に問い合わせて(`auth_request`)から配る。未ログインは `/account/login?next=…` へ 302(`/search/`・`/chat/` は、guest が有効なら配る)、管理者でない利用者の `/admin/` は 403 のページになる(`/account/` と、Search・Chat のアセットは認証しない)。設定は `apps/web/nginx/default.conf`
- **公開**: `127.0.0.1:${WEB_HOST_PORT:-8090}`(コンテナ内は 80 固定)。ブラウザで `http://127.0.0.1:8090/search/`(Search View)・`http://127.0.0.1:8090/chat/`(Chat View)・`http://127.0.0.1:8090/admin/`(Admin View)を開く(未ログインでは、`/admin/` と、guest が無効のときの `/search/`・`/chat/` はログイン画面に移る)
- **起動順**: `api` が healthy になってから起動する(`depends_on` の `service_healthy`。起動直後の `/api/` が 502 にならないようにするため)。逆に、**`api` は `web` を待たない**(`web` が落ちていても `api` は起動する)。`restart: unless-stopped`。nginx は `api` の名前解決を実行時に行うので、`api` が停止中でも `web` は起動できる
- **healthcheck**: イメージの `HEALTHCHECK`(`/healthz` の 200)をそのまま使う。`api` の Dashboard(EP-13)の `web` の判定も、同じ `/healthz` を確認し、2xx なら normal とする
- **`api` が止まっているとき**: `/api/` は Nginx の HTML の 502 になる(実機確認済み)。`/api/chat/` だけは、代理トークンを受け取れないので、Nginx が JSON の 503(`unavailable`)を返す。`/search/`・`/chat/`・`/admin/` は、ログイン状態を確認できないので 503 のページになる(`/account/` と `/healthz` は 200)。`api` が起動すれば復旧する(`web` の再起動は要らない)。`api` の Crawler 待ち(約 63 秒)の結果不明の JSON 504(`crawler_response_lost`)より先に Nginx が切れないよう、`proxy_read_timeout` は 90 秒にしている
- **再起動**: `docker restart <web のコンテナ>`(実機で確認。`docker compose restart web` は未確認)。なお、compose v2.3.3 の `docker compose up -d --no-deps --force-recreate web` は、`--no-deps` を付けても `depends_on` の `api` を起動する(実機で確認)ので、手順に使わない
- **イメージのビルド**: `apps/web/Dockerfile` が、Node のステージで `npm ci` → `npm run build`(`vue-tsc` → Admin・Search・Chat・account の `vite build`)を行い、`dist/`・`dist-search/`・`dist-chat/`・`dist-account/` を Nginx のイメージにコピーする。**ビルドには npm レジストリへの接続が必要**。ベースイメージ(Node・Nginx)はタグとダイジェストで固定している(更新の運用は Dockerfile の冒頭のコメント)。型生成(`gen:api`)はビルドで行わない

## `mcp` サービス

- **役割**: AI エージェントに、文書の検索・本文の取得・データソースの一覧の 3 つの Tool を提供する。接続の手順と Tool の使い方は [apps/mcp/README.md](../../apps/mcp/README.md)
- **接続先**: `http://api:8080` の Search API だけ。OpenSearch の接続情報は持たない
- **起動順**: `api` が healthy になってから起動する。`api` は `mcp` を待たない。`restart: unless-stopped`
- **healthcheck**: イメージの `HEALTHCHECK`(`GET /healthz`)をそのまま使う。`api` には接続しないので、`api` が止まっていても healthy のままで、Tool がエラーを返す。`api` が戻れば、`mcp` を再起動しなくても回復する(結合テストで確認済み)
- **ログ**: 失敗のときはエラーの内容をそのまま出すので、文書の本文の一部・検索語・内部の URL が含まれることがある
- **認証**: `/healthz` 以外は `Authorization: Bearer <API トークン>` が必須(ないと 401)。トークンの有効性と閲覧範囲は Search API が判定する(「[MCP の API トークン](#mcp-の-api-トークン)」)

## ループバックのみ公開する理由

ホストに publish するのは `web`(`127.0.0.1:8090`)と `mcp`(`127.0.0.1:8003`)だけである。`mcp` は API トークンが要り、`web` の管理の操作はログインが要る(検索と Chat は guest が有効ならログインなしで使える)が、どちらも TLS を持たないので、`0.0.0.0`(全 NIC)には公開しない。`.env` で変えられるのはホスト側のポートだけで、`ports` を `0.0.0.0` や、ホストを省いた書き方に変えない。外に出すときは「[外部に公開するときの条件](#外部に公開するときの条件)」に従う。

- **OpenSearch(9200)と Indexer(8000)は publish しない**。どちらも認証がなく、OpenSearch は利用者とセッションを書き換えられ、Indexer は `DELETE` でソースの文書を全削除できる。ホストの 9203・8000 を使うのは、結合テストの上書き(`tests/integration/*/compose.test.yaml`)と、上の開発用の一時的な手順だけ
- `api` と `chat` も publish せず、`web` が `/api/` で中継する。認証・認可は `api` が行い、`chat` は `api` に確かめてから動く。`api` の `/internal/`(代理トークンの発行と確認)は、`web`(Nginx)と `chat` が内部で呼ぶ口で、`web` はブラウザの要求を中継しない
- **Crawler は、この compose ではホストに公開しない**(設計書 `crawler-architecture-v0.6.md` 10 章のとおり)。Crawler API には認証がないため。ホスト上の任意のプロセスが、FileSystem Connector の `connector_config.root` に `/data/documents` 以外のコンテナ内のパスを登録して、Crawler の実行ユーザーが読める(対象の拡張子の)ファイルを OpenSearch に索引できてしまうため。ホストの結合テスト(pytest)だけは、`tests/integration/crawler/compose.test.yaml` が `127.0.0.1:8001` に publish する(`CRAWLER_HOST_PORT` でホスト側のポート番号だけ変えられる)。Admin API(`api`)のように内部ネットワークから呼ぶ側は、サービス名(`http://crawler:8001`)で呼ぶので、Crawler の publish は不要(`api` はそうしている。`api` 自身もホストに公開せず、`web` が中継する)。将来は、Connector が許可するルートディレクトリを制限する仕組みが望ましい(未対応)
- コンテナ間は、サービス名(`http://opensearch:9200` など)で通信する。認証のない OpenSearch・Indexer・Crawler に届くのは、`backend` ネットワークのコンテナだけ(「[内部ネットワークと Web Connector](#内部ネットワークと-web-connector)」)
- **OpenSearch の Security Plugin は有効にしない**。分離の後に OpenSearch に届くのは、読み書きが必要なサービスだけで、証明書と資格情報の運用が増えるのに見合わない。次のどれかに当たるときに再検討する: OpenSearch を別のホストやマネージドサービスに移す、複数ノードにする、`backend` に利用者の要求を直接受けるサービスを足す、索引ごとに書き込みの権限を分ける、社内規程が保存先の認証を求める
- Docker を操作できる人は、ホストの管理者として信頼する

## OpenSearch のバージョン固定方針

- `opensearch` のイメージは、`opensearchproject/opensearch:3.9.0` に `analysis-kuromoji` と `analysis-icu` を加えた `loreley-opensearch:3.9.0`(`infra/opensearch/Dockerfile`。公式イメージと取り違えないように名前を分ける)。`opensearch-init` は HTTP で索引を作るだけなので、公式イメージのまま使う
- ベースの公式イメージは、パッチまでのタグで固定し、`latest` は使わない(取得のたびに変わらないため、再現できる)。ダイジェストは固定しない(タグの固定で足りると判断した)
- 本体とプラグインの版は一致が必要。Dockerfile はプラグインを名前で指定して導入するので、本体と同じ版が取得され、版は `OPENSEARCH_VERSION` の 1 か所で決まる。版を変えたら `docker compose up -d --build` でビルドし直す
- Indexer・Crawler・api・mcp の結合テストも、この独自イメージを使う(各 `compose.test.yaml` が `compose.yaml` に重ねるため)
- 3.9.0 を選んだ理由: 2026-11-13 時点で Docker Hub にある最新の版のため。Indexer が使う opensearch-py は 3.2.0(PyPI の最新)。この組み合わせで結合テストが通ることを確認した。以前の既定は 2.19.7(2.19 は maintenance 系列で、opensearch-py 3.2.0 の CI が検証対象とする系列)で、同じ結合テストが通っていた
- バージョンは `.env` の `OPENSEARCH_VERSION` で変えられる。上げるときは、結合テスト(`tests/integration/indexer`・`crawler`・`api`・`mcp`・`chat`)を通してから使う。索引の作り直しが要るかも確認する
- 確認した実体(参考): `opensearchproject/opensearch:3.9.0`(ダイジェスト `sha256:3b55f6b6249cfdb92b52ee59adc8a266203ba9ef9f5d82544fad6f1af2f3609e`、build_hash `4ee42a94`、Lucene 10.5.1、JDK 25.0.4.1)。単一ノード・セキュリティプラグイン無効(`DISABLE_SECURITY_PLUGIN`)で起動し、Indexer が接続して起動時の整理まで完了し、結合テスト 40 件が通ることを確認した(結果は [indexer-integration.md](../../docs/v0.x/test-results/indexer-integration.md))
- 3.9.0 は、ヒープ 512m の環境で起動に 1〜2 分かかった(1 回の測定の目安。2.19.7 より遅い)。ヘルスチェックの `start_period` は 60 秒のまま(猶予は 60 秒 + 10 秒 × 12 回)で、結合テストは 3.9.0 で 2 回成功した。ただし初回の 1 回は、`opensearch` が unhealthy になって起動に失敗した(原因は未特定)。環境が遅く、この猶予を超える場合は、`compose.yaml` の `start_period` を延ばす
- 2.19.7 と 3.9.0 以外のバージョンは未確認

## `loreley-deletions` のマッピングは仮定義、`loreley-jobs`・`loreley-sources` は Crawler に合わせて定義

- `infra/opensearch/schema/deletions.json`: 設計書(loreley-deletions v0.10)は、マッピング全体を未決(U-2)とし、Indexer が実装で前提とする項目だけを置いている。Indexer が書く項目(`records.py` の `to_body()` の全キー)を `dynamic: strict` で定義した仮定義であり、設計確定時に置き換える。
- `infra/opensearch/schema/jobs.json`: Indexer が読む 4 項目(`owner`・`job_id`・`lease_expires_at`・`enabled`。型は変えていない)に、Crawler が絞り込み・並べ替えに使う項目(`record_type`・`source_id`・`status`・`queued_at` など。`crawler-architecture-v0.6.md` 3.1 のマッピング案)を足して**拡張した**。`dynamic: false` のまま(未定義の項目は索引せず保存する)。`settings_snapshot`・`finish_notice`・`registration`・`deletion_summary`・`warnings` は索引しない object。Crawler の結合テスト(13 件)と Indexer の結合テスト(40 件)が、この定義で通ることを確認した。
  - 制約: `enabled` は boolean、`lease_expires_at` は date で定義しているため、型に合わない値の文書(例: `enabled` が真偽値でない)は OpenSearch が書き込みを拒否する。Indexer の fail-closed 分岐(不正なロック文書の扱い)は、この環境では実機で再現できない。
- `infra/opensearch/schema/sources.json`(新設): `loreley-sources`(データソース設定。Crawler だけが書く)を `dynamic: strict` で定義した(項目は `crawler-architecture-v0.6.md` 3.1・3.2。`connector_config` は索引しない object)。定義にない項目の書き込みは OpenSearch が拒否する。`opensearch-init` が `SOURCES_INDEX_NAME` の名前で作る。
- **既存のボリュームでも、`loreley-jobs` の拡張は init が `PUT _mapping` で足す**(`loreley-sources` は、無ければ作る)。拡張前の定義の索引で、足す前は `status` の検索が 0 件、足した後は 1 件になることと、再実行しても結果が変わらないことを実機で確認した。結合テスト `test_01_startup.py` に、旧定義の索引を使うテストを 1 件置いている。

## トラブルシュート

実機で起きた事象と、起きていない(想定の)事象を分けて書く。**想定(未確認)**は、実機で再現していない。

### `docker compose up -d --wait` が戻らない(実機で確認)

- 事象: compose v2.3.3 で、全サービスが `Healthy` / `Exited(0)` になったあとも、コマンドが戻らない(2 回再現)
- 対処: `--wait` を付けずに `docker compose up -d` を使い、`docker compose ps` で opensearch・indexer が healthy になるのを確認する。すでに待ち続けている場合は、そのコマンドを中断してよい(実機では、中断したあともスタックは起動したままだった。`ps` で確認する。なお、`timeout` 相当で docker CLI だけを止めると、compose のプロセスが残ることがあった)
- 原因は特定していない(`opensearch-init` のような終了済みの使い捨てサービスを待ち続けている可能性があるが、未確認)。新しい compose では直っている可能性があるが、未確認

### `opensearch` のビルドが失敗する(想定。未確認)

- 想定: `docker compose up -d --build` の `opensearch` のビルドで、`opensearch-plugin install` が `artifacts.opensearch.org` に接続できず失敗する
- 対処(案): ネットワーク(プロキシなど)を確認して、ビルドをやり直す。オフラインでの導入手順は用意していない

### ポートが衝突する

- 実機で確認したこと: OpenSearch のホスト側ポートを別のプロセスが使っているとき(以前の既定ポートで確認した)、`scripts/run-indexer-integration-test.sh` が事前確認で検出し、原因と対処を表示して終了コード 1 で中止する(スタックには触れない)。`scripts/run-crawler-integration-test.sh` も、8001 を塞いだ状態で同様に中止した(スクリプトの修正前の版での確認)。以前の既定ポートでの実測では、起動した OpenSearch に `fess_config.coordinator` という索引が現れた。**索引名から Fess が書き込んだと推定**している(書き込んだプロセスの特定は未確認)。OpenSearch のホスト側ポートを別のアプリが使う・接続している環境では、同様に索引が作られることがある(`loreley-*` には影響しなかった)
- 想定(未確認): `docker compose up` を直接実行した場合は、`bind: address already in use` で `web` または `mcp` の起動に失敗する
- 対処(案): 使用中のプロセスを止める。または `.env` の `WEB_HOST_PORT` / `MCP_HOST_PORT` を変える(結合テストのスクリプトは 9203・8000・8001・8080・8090・8003 に固定するので、変えられない)

### `/api/` が HTML の 502 になる(実機で確認)

- 事象: `web` 経由の `/api/` が Nginx の HTML の 502(`/api/chat/` は JSON の 503)を返し、View は 503 のページになる。`api` が停止している(または起動していない)とき
- 対処: `docker compose ps` で `api` の状態を確認し、`docker compose logs web api` で原因を見る。`api` が起動(healthy)すれば `/api/` は復旧する。`api` の `/healthz` は `docker compose exec api python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/healthz').read())"` でコンテナ内から確認する(ホストの 8080 にはつながらない)

### ログインや API が 503(`setup_incomplete`・`unavailable`)になる

- `setup_incomplete`: 管理者 `admin` の作成が終わっていない。`docker compose logs api` を見る。起動直後なら数秒で解ける。`initial setup is waiting for indices` は `opensearch-init` が索引を作っていない(`docker compose up -d`)。公開構成で初期パスワードが `admin` のときは、「[外部に公開するときの条件](#外部に公開するときの条件)」
- `unavailable`: `api` が OpenSearch を読めない

### ログインが 403(`origin_not_allowed`)になる

ブラウザで開いている Origin が、構成と合っていない。ローカル構成(`LORELEY_PUBLIC_ORIGIN` が空)は `http://127.0.0.1`・`http://localhost`・`http://[::1]` だけ、公開構成は `LORELEY_PUBLIC_ORIGIN` と同じ Origin だけを受け付ける。

### `web` のビルドが失敗する(想定。未確認)

- 想定: `docker compose up -d --build` の `web` のビルドで、`npm ci` が npm レジストリに接続できず失敗する(ビルドには接続が必要。実行時は不要)
- 対処(案): ネットワーク(プロキシなど)を確認して、ビルドをやり直す

### OpenSearch が OOM で落ちる(exit 137)(想定。未確認)

- 想定: Docker に割り当てたメモリが足りない。`docker compose ps -a` で `opensearch` が `Exited (137)` になる。確認環境(約 3.8GiB)では起きなかった
- 対処(案): Docker のメモリを増やす、または `OPENSEARCH_HEAP_SIZE` を下げる

### `opensearch-init` が失敗する(想定。未確認)

- 想定: `docker compose logs opensearch-init` に HTTP ステータスと応答本文が出る(スクリプトは失敗時に非 0 で終了する。コードの確認で、実機で失敗させてはいない)。`indexer` は起動しない
- 対処: 原因を直して `docker compose up -d` をやり直す(冪等)

### `opensearch` / `indexer` が unhealthy のまま(想定。未確認)

- 想定: `opensearch` は JVM の起動待ち(`start_period` 60 秒)、`indexer` は起動時の整理待ち(イメージの `start-period` 120 秒)。OpenSearch 3.9.0 の JVM 起動は 1〜2 分かかった(1 回の測定の目安)。猶予(60 秒 + 10 秒 × 12 回)を超えると unhealthy になる(初回の結合テストで 1 回発生。原因は未特定)。OpenSearch 2.19.7 では、この待ちは 20 秒程度だった(上記の目安は 2.19.7 での値)
- 対処(案): `docker compose logs` で原因を確認し、待っても変わらなければメモリを確認する
