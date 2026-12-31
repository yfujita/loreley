# Loreley Crawler

社内ドキュメントのデータソースを巡回し、Indexer に登録を依頼するコンポーネント。ジョブ・ロック・リースの管理、削除(ソース削除ジョブを含む)の起動と結果の確認、定期起動を担う。設計は `docs/v0.x/system-design/crawler/` の最新版(`crawler-architecture`(以下 arch)、`crawler-api`(以下 api)、`crawler-module-structure`(以下 module)、`crawler-design-decisions`、Connector は `connector/` の interface・file-system・web。版番号が最大のもの)を正とし、本書は起動・設定・運用の要点をまとめる。本文の 2〜10 章が版を付けて引く文書は、その記述を書いた時点の版である。

**設計書の位置づけ**: これらの設計書は、2026-11-16 にユーザーが現行版全体を承認した(`-P-` は**承認済みの案**。案を変えるにはユーザー判断が要る)。ただし「確定」(`-K-` の ID)は従来どおりユーザー回答・既承認文書の引用だけで、承認は確定への格上げでも仮値の確定でもない。承認の対象は decisions v0.3 の4章の10件(と CM-U-4・CA-U-3)を含み、それ以外の未決(`-U-`)は未決のまま(例: CA-U-18 実機確認、arch U-24 フラグの書き込み手段)。実装で決めた内容は設計書の新版に反映済みで、承認の対象ではない(各設計書の冒頭参照)。ID の接頭辞は、`CA-`=arch、`CAPI-`=api、`CM-`=module、`CFS-`=FileSystem Connector 設計書、`CI-`=Connector interface 設計書。本書で「案」と書いた挙動は承認済みの案を指す。未決と書いた挙動は変わりうる。

**作業記録への参照**: 採用した案の一覧・仮値一覧・決めた内容・持ち越し一覧・最終検証の結果は、`agent_tasks/20261113_implement_crawler/0021-final-summary.md`(P9 完了後の最終整理。作成時点の記録で、案が変わっても更新されない)にある。設計書の改版依頼は、同じ作業記録の §5(0006〜0020 の各作業記録の改版依頼を指す)に集約されていたもので、2026-11-16 に設計書の新版(arch v0.4・api v0.4・module v0.5・decisions v0.4・connector v0.3)へ反映した(`0023-approve-and-revise-design.md`)。

**用語**: 本書で「Crawler の HTTP API」は、Crawler が公開する 6 つの API(クロール起動など。api)と `GET /healthz` を指す。製品の Admin API(`apps/api`。管理者向けの窓口)とは別で、Crawler の HTTP API は Admin API から呼ばれる。

## 1. 概要

- **責務**: データソース(FileSystem と Web サイト)の列挙・取得、Indexer への開始通知・`last-seen`・バッチ登録・終了通知、削除結果の確認(Status API のポーリング)、ジョブとソース単位のロック(リース+ハートビート)の管理、ソース削除ジョブ(arch 8章)、定期起動(Scheduler)、中断したクロールの途中再開(6 章)、Crawler の HTTP API(Admin API から呼ばれる)の受け口
- **MVP の前提**: 単一ホスト・単一 Crawler・直列実行(Job Runner は 1 スレッドで、ジョブを 1 件ずつ実行する)・認証なし。ソース単位のロック・Job Runner・取り消し要求・起床通知はプロセス内にあり、**複数プロセス・複数 Crawler は対象外**
- **認証・認可がない**: Crawler の HTTP API(クロール・ソース削除ジョブの起動、ロック解放、設定の登録・更新)は、内部ネットワークにだけ置き、ホストや外部に公開しない(api 3.1)。`deploy/compose/compose.yaml` はホストに公開しない。結合テスト用の `tests/integration/crawler/compose.test.yaml` だけが、ホストのループバック(`127.0.0.1:8001`)に publish する(`deploy/compose/README.md`)
- **他モジュールとの関係**: Indexer と HTTP で直接通信する(メッセージブローカーなし)。OpenSearch の `loreley-sources`(データソース設定。Crawler だけが書く)と `loreley-jobs`(ジョブ・ロック・スキップ記録・原本サイズ超過記録。Crawler が書く。メンテナンスフラグは**読み取りのみ**)に読み書きする。クロールの途中の状態は `loreley-crawl-state` に読み書きする(Crawler だけが使う。6 章の「中断したクロールの再開」)。検索インデックスと `loreley-deletions` は読まない・書かない(Indexer だけが書く)。**索引とマッピングは作らない**(作成は `opensearch-init`。9 章)
- **削除の判断・実行はしない**: 削除は Indexer の Deletion Manager が行う。Crawler は終了通知(列挙の完了と件数)を送り、結果を確認するだけ
- **Web サイトの取り込み**: 設定・使い方・既知の制約は 11 章。infra の前提作業(9 章)と結合テスト(8 章)は、別タスクで実施した
- **現在のステータス**: 単体テストに加え、結合テスト(`tests/integration/crawler`。compose で実 OpenSearch・実 Indexer・実 FileSystem(Docker の bind mount)に接続。2026-11-16 に OpenSearch 3.9.0 で 13 件成功(結果記録の時点)。その後テストを足し、2026-12-31 時点で 51 件で、全件成功。結果記録は `docs/v0.x/test-results/crawler-integration.md`)を実施した。主要フロー・件数照合・TTL 削除・ソース削除・メンテナンスフラグは実機で確認済み。**権限エラー(`skip` 記録)・10,001 件超・並行時の原子性・`docker stop`・起動時の回復・実 NFS/SMB などは未実施**(8 章)。infra の前提作業(索引定義・compose の `crawler` サービス)は済み(9 章)

## 2. 構成

`src/loreley_crawler/` 以下のモジュールと、依存の向き(module 3章・6章。呼び出しは上から下へだけ)。

| モジュール | 役割 |
| --- | --- |
| `main.py` | エントリポイント(composition root)。組み立て、起動順・停止順、起動時の回復の呼び出し、スレッドの起動、Job Runner への実行対象(`crawl`・`source_delete`)の注入 |
| `config.py` | 環境変数の読み込みと、起動時の整合性検査(4 章) |
| `api` | Crawler の HTTP API(6 つ+`GET /healthz`)の受け口。形式の検証と受け渡しだけで、業務判断をしない |
| `scheduler` | 定期起動の時刻の判定と、受付の呼び出し |
| `sources` | `loreley-sources` のデータソース設定の登録・更新・読み取り・削除と、値の検証 |
| `jobs` | ジョブの記録(`records/`)、ロックとハートビート(`locks/`)、受付・取り消し・ロック解放・起動時の回復・Job Runner |
| `crawl` | クロールジョブの実行(列挙・`last-seen`・取得・バッチ登録・終了通知・ポーリング、リトライとスキップの判断) |
| `source_delete` | ソース削除ジョブの実行(arch 8.1 の順 0〜6) |
| `documents` | Connector の結果を Crawler の規則に合わせる共通処理(識別子の規則、`document_id`、`content_hash`) |
| `crawl_state` | クロール状態(途中再開に使う実行・探索対象・文書の状態)の型と、保存先の抽象 `CrawlStateStore` |
| `connectors` | データソースの列挙・取得(`interface/` に型、`filesystem/` に FileSystem)と、`connector_type` から実装を引くレジストリ |
| `infrastructure/opensearch` | Store 層の Repository(取得・作成・版条件つきの置き換えと削除・一覧・全件走査・バルク削除)と、`CrawlStateStore` の OpenSearch 実装 |
| `infrastructure/indexer_client` | Indexer の HTTP API のクライアント(urllib3) |
| `common` | 時計・日時・リトライ・ログ・表示用の文字列整形・エラー型(他に依存しない葉) |

依存(許可される import): `api`・`scheduler` → `jobs`・`sources`、`jobs` → `sources`・`opensearch`、`sources` → `opensearch`・`connectors`、`crawl` → `jobs`・`sources`・`documents`・`connectors`・`indexer_client`、`source_delete` → `jobs`・`sources`・`indexer_client`、`documents` → `connectors`。あわせて、`crawl`・`source_delete`・`infrastructure.opensearch` → `crawl_state`(`crawl_state` はほかの機能に依存しない)。`jobs` は `crawl`・`source_delete` を import しない(実行対象は `main.py` が渡す)。`connectors` は他のモジュールに依存しない。**この規則は `tests/architecture/` が import を AST で検査する**(module の R1〜R7・R10。R7 は「`main` が作る Repository は 3 つ(`loreley-sources` 用・`loreley-jobs` 用・ハートビート専用)」の検査を含む)。

実行の単位(単一プロセス・4 つ): HTTP ハンドラ(uvicorn。同期ハンドラ)、Job Runner(1 スレッド)、ハートビート(1 スレッド。ロック文書のリース更新)、Scheduler(1 スレッド)。

## 3. 起動方法

### ローカル

Python 3.12 と [uv](https://docs.astral.sh/uv/) を使う。必須の設定が 3 つある(4 章)。

```sh
cd apps/crawler
uv sync
LORELEY_CRAWLER_OWNER=crawler-1 \
LORELEY_CRAWLER_OPENSEARCH_URL=http://localhost:9203 \
LORELEY_CRAWLER_INDEXER_URL=http://localhost:8000 \
  uv run python -m loreley_crawler.main
```

compose は OpenSearch と Indexer をホストに公開しない。先に [一時的に publish する手順](../../deploy/compose/README.md#opensearchindexer-を一時的に-publish-する開発用)で 9203・8000 に出す。

`python -m loreley_crawler.main` は単一プロセスで uvicorn を起動する(`--workers`・`--reload` は使わない)。既定の待ち受けは `127.0.0.1:8001`(Indexer の 8000 と重ならない)。

### Docker

ビルドコンテキストは `apps/crawler`。

```sh
docker build -t loreley-crawler apps/crawler
docker run --restart unless-stopped \
  --network <OpenSearch・Indexer と共通のネットワーク> \
  --stop-timeout 30 \
  -v /path/to/documents:/data/documents:ro \
  -e LORELEY_CRAWLER_OWNER=crawler-1 \
  -e LORELEY_CRAWLER_OPENSEARCH_URL=http://opensearch:9200 \
  -e LORELEY_CRAWLER_INDEXER_URL=http://indexer:8000 \
  loreley-crawler
```

- **認証がないので、外部に公開しない**(1 章)。上の例は、ポートを publish していない。Crawler の HTTP API を呼ぶ側(Admin API など)と同じ Docker ネットワークに置く。ホストから確認するなら、ループバックだけに publish する(`-p 127.0.0.1:8001:8001`)。`0.0.0.0` への publish(`-p 8001:8001`)はしない
- `--rm` は、再起動ポリシーと併用できない(Docker がエラーにする)ので付けていない。`--network` は、`http://opensearch:9200` のような名前を解決するために指定する
- **`FileSystem Connector` が読むディレクトリは `:ro` でマウントする**(上の例の `-v ...:ro`)。Crawler は検索対象のファイルを書き換えない。マウント先のパスは、データソース設定の `connector_config` の `root` に書く(Connector 文書 `connector-file-system-v0.3.md`。5 章の例)
- **マウントしたファイルの権限**: Crawler は uid/gid 10001 で動く。マウントするディレクトリ・ファイルは、uid 10001(または others)が読める権限にする(ディレクトリは実行権限も)。`root` が読めなければ(他の所有者の `0700` など)ジョブが失敗し、配下のディレクトリが読めなければ、そのディレクトリをスキップする(ジョブの警告 `enumeration_errors_skipped`)。`0600` のファイルは `fetch_permission_denied` で、その文書だけスキップ(記録を残す)になる。ホスト側の権限を変えたくなければ、compose の `user:`(`docker run --user`)で、ファイルの所有者に合わせる
- OpenSearch に到達できない・設定が不正だと、起動時の処理(6 章)が失敗してプロセスが異常終了(終了コード非 0)する。再起動ポリシー(`--restart unless-stopped` など)を付ける。Compose なら、OpenSearch の `depends_on`(`condition: service_healthy`)と、索引を作る `opensearch-init` の正常終了(`service_completed_successfully`)で起動を待たせる。Indexer の起動は待たない(接続エラーはリトライの対象。arch 2.4)
- イメージは Python 3.12(slim。ベースイメージはタグとダイジェストで固定。Indexer と同じ値。運用は `Dockerfile` の冒頭のコメント)で、依存は `uv.lock` から入れる(dev 依存は含まない)。**非 root(uid 10001、ユーザー名 `crawler`)** で動く。ビルドツールは最終イメージに含まれない
- コンテナでは `LORELEY_CRAWLER_HTTP_HOST=0.0.0.0` が設定済み(既定の `127.0.0.1` では外から届かない)。`LORELEY_CRAWLER_HTTP_PORT` を変えたら、公開するポートも合わせる
- 接続先・認証情報などの設定は、イメージに焼き込まず実行時に環境変数で渡す(Docker の secrets や `_FILE` 形式は読めない)。環境変数は `docker inspect` で見えるので、その権限を絞る
- `HEALTHCHECK` は `GET /healthz`(間隔 15 秒、タイムアウト 5 秒、再試行 3 回)。**起動時の回復(OpenSearch への読み書き)が終わるまで接続自体できない**ため、`--start-period` を **180 秒**にしている(6 章)。起動が遅い環境や、タイムアウト・リトライの設定を伸ばしたときは、`--start-period` も伸ばす(`docker run --health-start-period 300s`、compose なら `healthcheck.start_period: 300s` で上書きできる)。`HEALTHCHECK` のホストは `127.0.0.1` 固定で、`HTTP_HOST` を特定の IP や IPv6 に変えるなら、`HEALTHCHECK` も合わせる
- 停止は SIGTERM(`docker stop`)。**停止の猶予は 30 秒以上にする**(Docker の既定 10 秒では足りないことがある。6 章。上の例の `--stop-timeout 30`)

### 開発

```sh
cd apps/crawler
uv sync                      # dev 依存(pytest、ruff、httpx2)を含めて入れる
uv run pytest
uv run ruff check
uv run ruff format --check
uv lock --check              # uv.lock が pyproject.toml と一致していること
```

`httpx2` は FastAPI の `TestClient` が要求するテスト用の依存で、本番イメージには含まれない。

`cronsim`(定期起動の cron 式の解釈。5 項目の厳密なパーサ)は本番の依存で、公開から 2 週間以上経った 2.7 を `>=2.7,<2.8` で固定している(2.8 は 2026-11-05 の公開。上げるときは、公開から 2 週間以上経ってから、テストを通して範囲を広げる)。

## 4. 設定(環境変数)

設定は環境変数のみ(`.env` は読まない)。接頭辞は `LORELEY_CRAWLER_`(下の表では省略)。値の形式が不正、または整合性検査に違反すると起動に失敗する。Web Connector の `WEB_*` は 11 章にまとめている。

**必須は 3 つ**: `OWNER`・`OPENSEARCH_URL`・`INDEXER_URL`。未設定だと、`invalid settings: LORELEY_CRAWLER_OWNER: missing; ...` のように、**環境変数名と検証の種別だけ**を標準エラー出力に出して終了する(終了コード 1)。値は、秘密値(`OPENSEARCH_PASSWORD` など)の漏洩を防ぐため出さない。

**時間・回数の既定値(リトライ・タイムアウト・猶予・ハートビート・Indexer API 別のタイムアウトなど)は、2026-12 の見直しで、計算と実測により確認した**(arch 11章。1 台の開発用 Mac での通常時の桁の確認。値は変えていない)。ただし、共通のリトライ(#71)と受付途中の猶予 60 秒(#70)は、構造的な問題が別 Issue に残るので**暫定維持**である。Scheduler の判定周期(30 秒)は未確認で、現行値を維持している。件数・容量の上限、ジッタの割合 0.2、HTTP の待ち受け `127.0.0.1:8001` などは、設計書にない仮値のままである。無制限のリトライにならないよう、リトライは必ず有限にしている。クロール中に Indexer を再起動・停止すると、Crawler の再試行(待ち合計約 3 秒)が先に尽きてジョブが `failed`(`indexer_unavailable`)になる(失敗したら Indexer が healthy になってからクロールを再実行する。Indexer 専用の再試行は #71)。

### 必須・接続・HTTP・ログ

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `OWNER` | (必須) | Crawler の安定した ID。再起動の前後で同じ値にする(ロックの所有者。256 バイト以内・制御文字なし) |
| `OPENSEARCH_URL` | (必須) | Store 層の OpenSearch の URL。認証情報を URL に埋め込めない(次の項目で渡す) |
| `INDEXER_URL` | (必須) | Indexer の URL(パス・クエリなし) |
| `HTTP_HOST` | `127.0.0.1` | 待ち受けアドレス(コンテナのイメージでは `0.0.0.0`) |
| `HTTP_PORT` | `8001` | 待ち受けポート(1〜65,535) |
| `LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR`(小文字も可) |
| `OPENSEARCH_USERNAME` / `OPENSEARCH_PASSWORD` | 未設定 | Basic 認証。両方を指定するか、両方なし。パスワードは秘密値(ログでは伏せる) |
| `OPENSEARCH_VERIFY_CERTS` | `true` | TLS 証明書の検証 |
| `OPENSEARCH_CA_CERTS_PATH` | 未設定 | CA 証明書のパス |
| `OS_STORE_REQUEST_TIMEOUT_SECONDS` | `30.0` | Store 層の通常のリクエストのタイムアウト(秒) |
| `OS_HEARTBEAT_REQUEST_TIMEOUT_SECONDS` | `10.0` | ハートビート専用クライアントのタイムアウト(秒) |
| `SOURCES_INDEX_NAME` / `JOBS_INDEX_NAME` | `loreley-sources` / `loreley-jobs` | 索引名。2 つは別の名前にする(同じだと起動に失敗する。記録 ID の衝突を防ぐため)。**`JOBS_INDEX_NAME` は、Indexer の `LORELEY_INDEXER_JOBS_INDEX_NAME`・`opensearch-init` の `JOBS_INDEX_NAME` と同じ値にする**(Indexer はロックとメンテナンスフラグをここから読む) |
| `CRAWL_STATE_INDEX_NAME` | `loreley-crawl-state` | クロール状態の索引名。`SOURCES_INDEX_NAME`・`JOBS_INDEX_NAME` と別の名前にする(同じだと起動に失敗する)。`opensearch-init` の `CRAWL_STATE_INDEX_NAME` と同じ値にする |
| `SCAN_PAGE_SIZE` / `SCAN_PIT_KEEP_ALIVE_SECONDS` / `SCAN_REQUEST_TIMEOUT_SECONDS` / `BULK_DELETE_BATCH_SIZE` | `1000` / `60` / `60.0` / `1000` | 全件走査(PIT+`search_after`)とバルク削除 |

### Indexer への要請

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `INDEXER_CONNECT_TIMEOUT_SECONDS` | `10.0` | 接続のタイムアウト(秒) |
| `INDEXER_START_TIMEOUT_SECONDS` / `INDEXER_FINISH_TIMEOUT_SECONDS` / `INDEXER_STATUS_TIMEOUT_SECONDS` | `30.0` | 開始通知・終了通知・Status |
| `INDEXER_LAST_SEEN_TIMEOUT_SECONDS` | `60.0` | `last-seen` |
| `INDEXER_REGISTER_BATCH_TIMEOUT_SECONDS` | `300.0` | バッチ登録 |
| `INDEXER_DISCARD_DELETIONS_TIMEOUT_SECONDS` | `600.0` | ソース削除 1(破棄) |
| `INDEXER_DELETE_DOCUMENTS_TIMEOUT_SECONDS` | `4200.0` | ソース削除 2(文書の全削除) |
| `INDEXER_DELETE_DELETION_RECORDS_TIMEOUT_SECONDS` | `60.0` | ソース削除 3(削除記録の削除) |
| `RETRY_MAX_ATTEMPTS` / `RETRY_INITIAL_BACKOFF_SECONDS` / `RETRY_BACKOFF_MULTIPLIER` / `RETRY_MAX_BACKOFF_SECONDS` / `RETRY_JITTER_RATIO` | `3` / `1.0` / `2.0` / `30.0` / `0.2` | リトライ(最初の 1 回を含む試行回数、待ちの初回・倍率・上限、ジッタの割合) |

### Indexer の上限(起動時の整合性検査用)

Indexer のリクエストの上限(超えるとリクエスト全体が 400 になる)を、Crawler の値と突き合わせるために渡す。**Indexer の設定名(`LORELEY_INDEXER_` を除いた名前)の前に `INDEXER_` を付けた名前**で読む(CM-U-9 の仮置き(a)。Crawler 自身の `LORELEY_CRAWLER_MAX_RAW_BYTES`(原本 1 件の上限)と取り違えないため)。Indexer に渡した値と**同じ値**を渡す。

| 環境変数 | 既定 | 対応する Indexer の設定(`LORELEY_INDEXER_...`) | 比べる Crawler の値 |
| --- | --- | --- | --- |
| `INDEXER_MAX_RAW_BYTES` | 未設定 | `MAX_RAW_BYTES` | `MAX_RAW_BYTES`(原本 1 件) |
| `INDEXER_MAX_BATCH_DOCUMENTS` | 未設定 | `MAX_BATCH_DOCUMENTS` | `BATCH_MAX_DOCUMENTS` |
| `INDEXER_MAX_BATCH_BYTES` | 未設定 | `MAX_BATCH_BYTES` | `BATCH_MAX_RAW_BYTES` |
| `INDEXER_MAX_REQUEST_BODY_BYTES` | 未設定 | `MAX_REQUEST_BODY_BYTES` | `BATCH_MAX_RAW_BYTES` の 4/3 倍(base64 後) |
| `INDEXER_MAX_LAST_SEEN_IDS` | 未設定 | `MAX_LAST_SEEN_IDS` | `LAST_SEEN_MAX_IDS` |
| `INDEXER_SKIP_OVERSIZE_ID_LIMIT` | 未設定 | `SKIP_OVERSIZE_ID_LIMIT` | `FINISH_ID_LIST_WARNING_THRESHOLD` |

- **未設定の項目は、警告を出して、その項目の検査を省略する**(起動は続く。警告は、検査を省略した項目の名前だけを出す)。Indexer は既定値で動くことが多いので、Indexer の上限を環境変数で変えていないときも、本番では上の 6 つを Indexer の実際の値に合わせて渡すこと(検査が素通りすると、上限超過が本番のジョブの途中の 400 で初めて分かる)

### ジョブ・ハートビート・Scheduler・実行

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `RUNNER_SCAN_INTERVAL_SECONDS` | `5.0` | Job Runner の走査間隔(秒。起床通知の取りこぼし対策) |
| `ADMITTING_LOCK_GRACE_SECONDS` | `60.0` | 受付の途中とみなすロックの長さ(秒) |
| `HEARTBEAT_LEASE_SECONDS` / `HEARTBEAT_INTERVAL_SECONDS` / `HEARTBEAT_RETRY_INTERVAL_SECONDS` / `HEARTBEAT_STOP_TIMEOUT_SECONDS` | `300` / `100` / `10` / `30` | リース・更新間隔・更新失敗の再試行間隔・停止の待ち(秒)。再試行間隔 < 更新間隔 < リース。停止の待ち ≥ `OS_HEARTBEAT_REQUEST_TIMEOUT_SECONDS` の 2 倍 |
| `SCHEDULER_CHECK_INTERVAL_SECONDS` | `30.0` | Scheduler の判定周期(秒) |
| `TIMEZONE` | `UTC` | 定期起動の `schedule_cron` を解釈するタイムゾーン(IANA 名。例 `Asia/Tokyo`。全ソース共通)。不正な名前は起動に失敗する(`invalid scheduler settings: timezone must be an IANA time zone name`。値は出さない)。`UTC` は OS のタイムゾーンデータを使わない。ほかの名前のデータはイメージの OS(`/usr/share/zoneinfo`)のものを使う。夏時間のある TZ の存在しない時刻(春)は cronsim に従い、2 回ある時刻(秋)は 1 回だけ起動する |
| `CHUNK_SIZE` | `500` | チャンクの文書数 |
| `LAST_SEEN_MAX_IDS` | `500` | 1 回の `last-seen` の `document_ids` の件数 |
| `BATCH_MAX_DOCUMENTS` / `BATCH_MAX_RAW_BYTES` | `20` / `33554432`(32 MiB) | バッチ登録 1 回の文書数・原本の合計バイト数 |
| `CONSECUTIVE_SKIP_LIMIT` | `20` | 連続スキップでジョブを `failed` にする件数。列挙・取得・登録の 3 つの段階に同じ値を使い、段階ごとに別々に数える。失敗理由は、列挙が `enumeration_failed`、取得・登録が `skip_limit_exceeded` |
| `CRAWL_RESUME_MAX_AGE_SECONDS` | `604800`(7 日) | 中断したクロールを再開できる期間(状態の最終更新から)。過ぎると最初から始める。1 以上 |
| `CRAWL_STATE_TARGET_PAGE_SIZE` | `100` | 未処理の探索対象(Web の URL・ファイルシステムのディレクトリ)を 1 回に読む件数(1〜1,000) |
| `CRAWL_STATE_SETTLE_TARGETS` / `CRAWL_STATE_SETTLE_DOCUMENTS` | `20` / `100` | 調べ終えた対象・処理した文書の結果を、まとめて状態に書く件数(1 以上)。件数に達しなくても、一定の時間(5 秒)や区切りで書く |
| `CRAWL_STATE_WRITE_BATCH_SIZE` | `500` | 状態の索引に 1 回にまとめて書く件数(1〜1,000) |
| `INVALID_ID_EXAMPLE_LIMIT` | `20` | 識別子エラーの例として記録する件数 |
| `FINISH_ID_LIST_WARNING_THRESHOLD` | `8000` | 終了通知の ID 一覧(スキップ・サイズ超過)の合算件数の警告閾値 |
| `POLLING_INTERVAL_SECONDS` / `POLLING_TIMEOUT_SECONDS` / `POLLING_MAX_CONSECUTIVE_FAILURES` | `5.0` / `1800.0` / `3` | 削除結果(Status)のポーリング |
| `WARNINGS_MAX_ENTRIES` / `PREVIOUS_CRAWL_LOOKUP_JOBS` | `20` / `10` | ジョブの `warnings` の件数上限・0 件列挙の警告のために見る過去のジョブの件数 |
| `MAX_RAW_BYTES` | `20971520`(20 MiB) | **Crawler 自身の**原本 1 件の上限(`INDEXER_MAX_RAW_BYTES` とは別。取り違えない) |
| `MAX_ENUMERATED_DOCUMENTS` / `DISPLAY_MAX_CHARS` | `500000` / `200` | 列挙の上限件数・ログと応答に出す文字列の長さ |
| `FS_MAX_PATTERNS` / `FS_MAX_PATTERN_BYTES` / `FS_READ_CHUNK_BYTES` / `FS_MESSAGE_PATH_MAX_CHARS` | `100` / `1024` / `1048576` / `200` | FileSystem Connector(パターンの数・長さ、読み取りの単位、説明文のパスの長さ) |

### 起動時の整合性検査

次を満たさないと、OpenSearch への接続・起動時の回復・HTTP の受け付けのどれも始めずに、起動に失敗する(arch 10章)。違反は、項目名と数値だけを出す(Indexer の上限・ハートビートの停止の待ちは、まとめて `startup consistency check failed: max_raw_bytes=20971520 exceeds MAX_RAW_BYTES=1000` の形式)。ハートビートの大小関係は `invalid heartbeat settings: require 0 < retry_interval < interval < lease`、索引名の同一は `startup consistency check failed: sources_index_name and jobs_index_name must differ`(数値なし)。

- Crawler の値 ≤ Indexer の上限(前節の表。上限を渡した項目だけ)
- `MAX_RAW_BYTES` ≤ `BATCH_MAX_RAW_BYTES`(原本 1 件がバッチに入らないと、上限内の文書が登録できない)
- `HEARTBEAT_STOP_TIMEOUT_SECONDS` ≥ `OS_HEARTBEAT_REQUEST_TIMEOUT_SECONDS` の 2 倍(ちょうど 2 倍は可)
- 再試行間隔 < 更新間隔 < リース(`HEARTBEAT_*`)
- `SOURCES_INDEX_NAME` ≠ `JOBS_INDEX_NAME`
- `CRAWL_STATE_INDEX_NAME` は、上の 2 つのどちらとも異なる

## 5. API

契約の詳細(項目・条件・冪等性・エラー)は api(`crawler-api-v0.6.md`)を参照。**パスとメソッドは設計書の承認済みの案**(CAPI-P)のとおり(エンドポイントの追加・変更は設計書の改版が先)。ヘルスチェック用の API を**置くこと自体はユーザー確定**(CAPI-K-9)。パス・応答の形は承認済みの案(CAPI-P-19・27)。

| API | メソッドとパス | 成功時の応答 |
| --- | --- | --- |
| クロール起動 | `POST /sources/{source_id}/crawl-jobs` | 202(受け付けたジョブ)。`force_delete`・`rewrite_mode`・`resume_if_available` を指定できる |
| ソース削除ジョブ起動 | `POST /sources/{source_id}/delete-jobs` | 202(受け付けたジョブ) |
| 取り消し | `POST /jobs/{job_id}/cancel` | 200(`queued` を取り消した)、202(`running` への取り消し要求を受けた。完了はジョブ記録で確認) |
| ロック解放 | `DELETE /sources/{source_id}/lock` | 200(ロックがなければ何もしない) |
| 設定の登録 | `POST /sources` | 201(同じ内容の再送は 200) |
| 設定の更新 | `PUT /sources/{source_id}` | 200 |
| ヘルスチェック(契約外。**案**) | `GET /healthz` | 200 `{"status": "ok"}` |

- エラー本文は共通形式 `{"error": {"code", "message", "retryable", "details"?}}`。`message` は固定文か、検証エラーの位置と型だけで、リクエストの値(本文・設定の中身・秘密値)は含まない。拒否は 404(`source_config_not_found`)、409(`source_deleting`・`maintenance_enabled`・`lock_held` など)、400(`invalid_request` など)、503(Store 層が使えない。`retryable=true`)、500(想定外)
- **`GET /healthz` は、6 つの API に数えない運用上の API**(置くことは確定、パス・応答の形は承認済みの案。上記)。ジョブ・設定・OpenSearch・Indexer の状態を調べず、200 を返すだけ。**起動時の回復が終わるまで、接続自体できない**(HTTP を開くのが回復の後のため。6 章)
- 設定の取得・一覧、ジョブの状態の取得、メンテナンスフラグの操作、設定レコードだけの削除の API はない(ジョブ状態・削除結果は、Admin API が `loreley-jobs`・`loreley-deletions` を読み取りのみで直接読む設計。api 1章)。**データソース設定の取得・一覧の経路は未決**(CAPI-U-2)。確認の手段は 6 章の curl の例(OpenSearch への直接の読み取り)
- 取り消しの対象は `crawl` ジョブだけ。`source_delete` ジョブは状態を問わず 409 `job_not_cancellable`(終了済みのジョブは 409 `job_already_finished`、存在しなければ 404 `job_not_found`)。ロック解放は**実行中でない**ロック(リース切れ・孤児ロック)だけで、実行中のジョブのロックは 409 `lock_in_use`(api 4.2・4.3)
- 定期起動は Scheduler が内部で行い、API ではない。定期起動は `force_delete`・`rewrite_mode`・`resume_if_available` を常に `false` にする
- **クロールのジョブの `succeeded` と `partially_succeeded`**: `partially_succeeded` は、識別子エラー(`invalid_external_id`)があるときだけ。列挙・取得・登録のスキップだけなら `succeeded` で、スキップは登録結果の `skipped_count`(取得・登録)と、ジョブの警告 `enumeration_errors_skipped`(列挙)で確認する

### 最初の一歩: データソースの登録とクロールの起動

Crawler の HTTP API は、Crawler の内部ネットワークから呼ぶ(以下は、`<crawler>` をコンテナのホスト名とポート(例 `crawler:8001`)に置き換える)。データソース設定の登録(`POST /sources`)。必須の項目は `source_id`・`connector_type`・`connector_config`・`ttl`・`ratio_threshold`・`min_delete_count`。`schedule_cron` は省略または `null` で、定期起動なし(手動のみ)。`description`(データソースの説明)は省略可で、省略または `null` は未設定。

```sh
curl -X POST "http://<crawler>/sources" -H 'Content-Type: application/json' -d '{
  "source_id": "docs-share",
  "connector_type": "file_system",
  "connector_config": {"root": "/data/documents"},
  "ttl": 2592000,
  "ratio_threshold": 0.3,
  "min_delete_count": 10,
  "schedule_cron": "0 3 * * *"
}'
```

- `connector_config` の項目(`root`・`include_patterns`・`exclude_patterns`・`follow_symlinks`・`include_hidden`)は FileSystem Connector 設計書(`connector-file-system-v0.3.md`)。`root` は、コンテナ内の絶対パス(`:ro` マウント先。3 章)。`ttl` は期限の秒数(例は 30 日)。`ratio_threshold`・`ttl`・`min_delete_count` は削除の判定に使う値で、Crawler は範囲を検証しない(0 以上 1 未満など。設計書では Admin API の領域。誤った値の影響は、`apps/indexer/README.md` の 9 章)。
- ファイルシステムが既定で取り込む拡張子は `.txt`・`.md`・`.markdown`・`.html`・`.htm`・`.pdf`・`.docx`・`.xlsx`・`.pptx`・`.csv`・`.tsv`(大文字小文字は区別しない。固定)。旧形式の Office(`.doc`・`.xls`・`.ppt`)とマクロ有効形式(`.docm`・`.xlsm`・`.pptm`)は対象外。CSV・TSV の文字コードは UTF-8 か CP932 で、UTF-16 で保存したファイルは本文の抽出に失敗する。
  - **既存のデータソースへの影響**: `.docx`・`.xlsx`・`.pptx`・`.csv`・`.tsv` は、設定を変えなくても、更新後の次のクロールから取り込まれる。要約が有効なら本文が LLM に送られる。取り込みたくなければ、更新の前に `exclude_patterns`(例: `**/*.csv`)を設定する。
  - Office が編集中に作る一時ファイル(`~$報告書.docx` など)も拡張子に一致し、本文の抽出に失敗する。除くには `exclude_patterns` に `**/~$*` を指定する。
- `description` は文字列または `null`(文字列以外は 400 の `type`、孤立サロゲートを含むと `format`)。Crawler は長さ・前後の空白を検証・加工せず、そのまま保存する(上限と空白の除去は Admin API)。`PUT /sources/{source_id}` は全置換なので、省略すると `null` で上書きされる。同じ内容かの判定(再送の 200・不一致の 409、更新の変更なし)にも含める。Indexer への開始通知には含めない。
- 登録に成功すると 201(`status: active`)。同じ内容の再送は 200。例のリクエストは、`file_system` の Connector を組み込んだ API を単体テストの fake 上で動かして、201 になることを確認した。
- **定期起動を有効にする**: `schedule_cron` に、標準の 5 項目の cron 式(分 時 日 月 曜日。例の `0 3 * * *` は毎日 03:00)を指定する(登録または `PUT /sources/{source_id}` の全置換で)。秒つきの 6 項目や `@daily` などの別名は受け付けず、400(`invalid_request`。`details.errors` の `schedule_cron` が、不正な式なら `format`、文字列でなければ `type`)になる。時刻は `LORELEY_CRAWLER_TIMEZONE`(未設定は UTC。全ソース共通)の暦で解釈する。式の解釈は cronsim に任せるので、英語名(`MON`・`JAN`)や `L` などの拡張も通る。夏時間のあるタイムゾーンでの存在しない・2 回ある時刻の扱いも cronsim に従う(運用は UTC・`Asia/Tokyo` の想定)。Scheduler は、前回の判定時刻(プロセスの起動時刻から始まり、判定のたびに進む)より後で最初に式に合う時刻が現在以前なら、1 回だけ起動する。**Crawler が動いていない間(停止・再起動・起動時の回復)に過ぎた時刻は起動しない**。ロック保持中・メンテナンス中などで見送った時刻も取り返さない。直前の手動クロールや設定の更新時刻は判定に使わない
- **クロールの手動起動**: `curl -X POST "http://<crawler>/sources/docs-share/crawl-jobs"`(ボディは省略可。`{"force_delete": false, "rewrite_mode": false, "resume_if_available": false}` と同じ。途中で止まったクロールの続きは `{"resume_if_available": true}`。6 章の「中断したクロールの再開」)。202 のとき、本文に受け付けたジョブ(`job_id`)が返る。進捗・結果は `loreley-jobs` のジョブ記録で確認する(Admin API が読む)。

## 6. 運用

### 起動順と起動の失敗

起動順(module 5.7。arch 10章): 設定の読み込みと整合性検査 → ログの設定 → 未設定の Indexer 上限の警告 → OpenSearch のクライアントの作成(接続はしない)→ 組み立て → **起動時の回復**(arch 5.8。前回の `running` ジョブを `failed`(`crawler_restart`)にし、不要なロックを削除する)→ Job Runner → Scheduler → HTTP の受け付け(uvicorn)。

- **回復が終わるまで、`/healthz` を含めて、どの API にも接続できない**(接続拒否に見える)。回復は OpenSearch への読み書きで、OpenSearch の応答が遅いと、1 回のリクエストが最大 `OS_STORE_REQUEST_TIMEOUT_SECONDS` × `RETRY_MAX_ATTEMPTS` + 待ち = 既定 30 × 3 + 約 3 = 約 93 秒かかる(読み取りタイムアウト型の障害を仮定した計算値で、保証された上限ではない)。`HEALTHCHECK` の `--start-period` は、これを踏まえて 180 秒にしている(回復の失敗の周期(約 93 秒)より長く、最小の 2 操作の最悪(約 186 秒)に近い値。不通時間の上限ではない)。Compose などで独自のヘルスチェックを設定するときも、同じ考え方で猶予を取る
- 設定エラー・整合性検査の違反・OpenSearch に接続できない・回復の失敗は、**HTTP を開く前に**、トレースバックを標準エラー出力に出して終了コード非 0 で終了する(メッセージに値・秘密は含まない)。再起動ポリシーに任せる

### 停止(SIGTERM)

**以下の挙動は設計書の承認済みの案**(CM-U-4。2026-11-16 に案どおり承認)。停止は SIGTERM(`docker stop`)で、uvicorn が受け付けを止め、続けて Scheduler・Job Runner に停止を要求して終了を待つ(各最大 5 秒)。

- **実行中のジョブの完了は待たず、最終状態の記録・ロックの解放といった終了処理もしない**(CM-U-4)。ジョブは `running` のまま、ロックも残り、**次回の起動時の回復が `failed`(`crawler_restart`)にしてロックを削除する**。これは承認済みの案(CM-U-4)のとおりで、データの安全性は変わらない(削除は Indexer の期限方式で、遅れるだけ)。再実行は管理者が改めてクロールを起動する(`resume_if_available=true` なら、途中から再開する)
- OpenSearch・Indexer の接続は閉じない(閉じると、実行中のジョブが途中で失敗の記録を試み、「終了処理をしない」方針とずれる。プロセスの終了に任せる)
- プロセスの終了コードは 0(uvicorn が再送した SIGTERM を受け流して正常に戻る)。**PID 1 の Linux コンテナでも終了コード 0**(fake のバックエンド・実 uvicorn で確認済み)。停止処理が走ったかは、ログ `the crawler stopped` で確認できる

**停止の時間予算と `stop_grace_period`**: 停止にかかる最大の時間は、uvicorn の graceful shutdown(最大 10 秒。接続が残っているとき)+ Scheduler の停止の待ち(最大 5 秒。Scheduler のリトライの待ち最大約 3 秒を含む)+ Job Runner の停止の待ち(最大 5 秒)で、足して **最悪約 20 秒**。Docker の既定の停止猶予(10 秒)を超えうる。さらに、処理中の HTTP ハンドラ(Store 層のリトライで最大約 90 秒)があると、終了はそれだけ遅れる。uvicorn の graceful shutdown の 10 秒と、join の 5 秒は、環境変数ではなく `main.py` の固定値(仮値)で、`HEARTBEAT_STOP_TIMEOUT_SECONDS`(ロックの解放のためにハートビートの停止を待つ上限)とは別。**compose の `stop_grace_period`(`docker run` なら `--stop-timeout`)は 30 秒以上にする**(`deploy/compose` で 30s を設定済み。実行中のジョブがある状態での `docker stop` の所要時間は未実施。8 章)。猶予を超えて SIGKILL されても、ジョブは次回の回復で `failed(crawler_restart)` になるので、安全性は変わらない。

### 中断したクロールの再開

Crawler は、クロールの途中の状態(探索の対象と、文書の処理状態)を `loreley-crawl-state` に保存する。停止・異常終了・取り消し・障害で止まったクロールは、次の手動起動で続きから実行できる。設計の正本は `docs/v0.x/system-design/crawler/crawl-state-v0.1.md`(以下 crawl-state)。

**使い方**: Admin View のデータソースの「クロール起動」で「中断したクロールがあれば途中から再開する」を選ぶ。API は `resume_if_available=true`(省略時は `false`)。

```sh
curl -X POST "http://<crawler>/sources/docs-share/crawl-jobs" \
  -H 'Content-Type: application/json' -d '{"resume_if_available": true}'
```

- 再開は**新しいジョブ**になる。202 は、再開できることを意味しない。再開するかはジョブの実行開始時に決まり、結果はジョブ記録の `resume`(`mode`・`new_run_reason`・再開元・引き継いだ件数。Admin View のジョブ詳細の「再開」)で確認する
- 処理済みの文書は、取得し直さずに `last-seen` を送り直す(中断が `ttl` より長くても、期限切れとして削除されないようにするため)。`ttl`・`ratio_threshold`・`min_delete_count` は再開時点の設定を使う
- 前回スキップした対象・文書は、もう一度処理する
- 文書が多いと、再開の直後は `last-seen` の送り直しが続き、進んでいないように見える(10,000 件ごとにログに件数が出る)
- 停止の直前に処理した分は、もう一度取得・登録する(Web では対象サイトへの要求が少し増える。再開したジョブの作成・更新の件数は、その分だけ少なく出ることがある)

**再開できないとき**は、拒否せず**最初から**クロールする。理由は `resume.new_run_reason` に残る。

| `new_run_reason` | いつ |
| --- | --- |
| `no_saved_state` | 中断したクロールがない(直前のクロールが完了した場合を含む) |
| `source_config_changed` | `connector_type` か `connector_config` が、中断したクロールと違う |
| `options_changed` | `force_delete` か `rewrite_mode` が違う |
| `expired` | 再開できる期間(`CRAWL_RESUME_MAX_AGE_SECONDS`)を過ぎた |
| `crawler_changed` | Crawler の更新で状態の形式・規則が変わった、または `MAX_RAW_BYTES` が違う |
| `previous_run_not_resumable` | 前回が、再開しても同じになる失敗(識別子の衝突・文書数の上限の超過・`document_id` の不一致)か、保存した状態の欠落を検出した |

**中断した状態は、次のときに破棄される**(置き換えられる)。続きから実行したいときは、ほかの起動より先に、中断したクロールと同じ設定・起動オプションで、再開を指定して手動で起動する。

- **定期起動**(常に最初からクロールする)
- 再開を指定しない手動起動。Admin View のジョブの「再実行」も、最初から実行する
- 再開を指定しても、最初からになった起動(設定や起動オプションの違いなど。上の表の `no_saved_state` 以外の理由)
- ソースの削除
- 再開できる期間を過ぎたとき

**再開したジョブが失敗するとき**: 再開では、取得元に届くことを確かめる。Web は起点の URL を要求し(通常の列挙の起点と同じ判定)、ファイルシステムは `root` が読めて空でないことを確かめる。

- 確かめるのは、開始時、前回スキップした分のやり直しが取得・登録の成功を挟まず `CONSECUTIVE_SKIP_LIMIT` 件失敗するたび、終了通知の前(スキップがあるとき)
- 届かなければ `failed`(`enumeration_failed`)になり、何も削除しない。中断した状態は残るので、取得元が戻ってから、もう一度再開できる
- Web では、確かめるたびに起点の数だけ対象サイトへの要求が増える(`max_pages` には数えない)

**残る限界**。当てはまりそうなときは、再開を指定せず新規で起動する。

- **取得元の一部だけの停止は検知できない**(`force_delete` を指定した再開は、調べられないページ・ディレクトリが残ると `enumeration_failed` で失敗し、何も削除しない。直らない場合は、再開せずに起動する): 起点は応答するのに配下の一部が止まっていると、前回スキップした分のやり直しの失敗は連続スキップの上限に数えないので、そのまま完了しうる。同じ理由で、連続スキップの上限で失敗したクロールも、再開を重ねると先へ進み、最後は完了しうる。スキップした文書は削除されないが、スキップしたページ・ディレクトリの先の、まだ見つけていない文書は守られない(削除の割合・最小件数のしきい値だけが止める。crawl-state 5.6)
- **再開したクロールは、1 つの時点の写しではない**(crawl-state 7.1): 調べ終えた対象への追加と、登録済みの文書の更新・削除は、次の新規クロールで反映される。中断中に削除された登録済みの文書は、次の新規クロールの後、`ttl` が過ぎるまで検索に残る。Web の robots.txt の変更は、再開後に調べる分にだけ効く。名前の文字の正規化だけを変える改名(NFD → NFC など)があると、`external_id_collision` で失敗しうる(何も削除しない)
- **ファイル共有の `root` の先を、別の共有に替えても検知しない**(空でなければ)。前の共有の登録済みの文書が残る
- `max_pages` で打ち切る Web のクロールは、中断すると対象になる URL が変わりうる
- **状態の索引 `loreley-crawl-state` の破損**: 一部の記録だけが失われると、検出できない場合がある(crawl-state 6.4)。破損が疑われるときは再開しない

中断中に取得元が変わっても、再開したクロールは範囲と `root` の外を読まない。ファイルシステムは、走査と取得の直前に実パスを確認する。`follow_symlinks=false` では、途中がディレクトリへのリンクに替わった対象は読まず、スキップ(ファイルは `fetch_not_found`)になる。`true` でも、`root` の外を指すものは読まない。

状態の索引は `opensearch-init` が作る(`dynamic: strict`。自動作成はしない)。**更新した環境では、`opensearch-init` を再実行する**(`docker compose up -d` で実行される)。完了したクロール・置き換えられた実行・期限切れの状態は、Job Runner がジョブの合間に消す。再開の判定と引き継いだ件数は、INFO ログ(`crawl mode: ...`・`inherited from the interrupted crawl: ...`)にも出る。

### メンテナンスフラグ(運用者の手動手順)

**以下の手順・形式は設計書の承認済みの案**(CA-U-3・CA-U-17 は案どおり承認。書き込み手段(arch U-24)は未決のまま)。メンテナンス(再インデックスなど。手順の全体は Indexer の arch 11章と `apps/indexer/README.md` の 8 章)では、**運用者が手動でフラグを立てる**(承認済みの案)。**Crawler はフラグを読むだけで、書かない**(Crawler の HTTP API にもフラグの操作はない)。Indexer も同じフラグを読む(登録と `last-seen` では確認せず、削除の判定・書き込み・要約の前に確認する)。

- **記録の形式**: `loreley-jobs`(`JOBS_INDEX_NAME`)の ID が `maintenance` の文書。項目は `enabled`(真偽値。Indexer の仮定義と同じ形式)。`record_type` は `maintenance`(arch 3.3 の記録種別。案。CA-P-37)。Crawler が読むのは `enabled` だけ
- **立てる**(以下の curl の `<OpenSearch の URL>` は `LORELEY_CRAWLER_OPENSEARCH_URL` の値、`<JOBS_INDEX_NAME>` は `LORELEY_CRAWLER_JOBS_INDEX_NAME` の値(既定 `loreley-jobs`)に置き換える。認証が要る OpenSearch では、`-u` などで認証情報を付ける):

  ```sh
  curl -X PUT "<OpenSearch の URL>/<JOBS_INDEX_NAME>/_doc/maintenance" \
    -H 'Content-Type: application/json' \
    -d '{"record_type": "maintenance", "enabled": true}'
  ```

- **下ろす**: 同じ文書を `"enabled": false` で置き換える(または `DELETE <OpenSearch の URL>/<JOBS_INDEX_NAME>/_doc/maintenance` で文書を消す。文書がなければ「立っていない」)
- **fail-closed**(Indexer の読み取りは設計書で確定(CA-K-18)。Crawler も同じ規則で読むのは承認済みの案): 文書があって `enabled` が**真偽値の `false` と明示されているときだけ**「立っていない」。`"false"`(文字列)・`0`・`null`・項目の欠落・真偽値でない値はすべて「立っている」とみなす(Indexer と同じ規則。形式の食い違いで、Indexer の書き込みを止めたまま Crawler だけ進む状態を作らないため)。意図せず立ったままにならないよう、下ろしたあとは文書を読み直して確認する
- **立っている間の Crawler**: クロール起動・ソース削除ジョブ起動は 409(`maintenance_enabled`)で受け付けない(定期起動も見送る)。実行中のクロールは、実行開始・開始通知・`last-seen`・バッチ登録の各試行の前と、終了通知(`enumeration_completed`)の初回送信の前の 1 回の確認で、フラグを見つけると以降の要請を止めて `failed`(`maintenance`)にする(終了通知の送信そのもの、リトライを含めては確認しない。確認点は取り消しだけ)。ソース削除ジョブは、Indexer への要請(順 1・2・4)の前だけ確認し、`failed`(`maintenance`)にして止まる(再実行で冪等に完了する)。**設定の登録・更新・取り消し・ロック解放は、フラグの影響を受けない**(api CAPI-P-17)。ソース削除ジョブの順 3(スキップ・サイズ超過記録の削除)と順 5(設定の削除)は、Crawler 自身の記録の削除なので確認しない
- **すでに始まっている書き込みは止めない**。フラグを立てる前に、実行中のジョブと Indexer の削除・要約が終わったことを確認する(Indexer の README 8 章)。終わらないときは、Crawler と Indexer を止めてから始める。Crawler 側の確認の手段(OpenSearch への読み取り。**実機では未確認**。標準の OpenSearch の API):
  - ソースのロックの有無(ロックがあれば、ジョブが実行中または受付中): `curl "<OpenSearch の URL>/<JOBS_INDEX_NAME>/_doc/lock-<source_id>"`(`"found": true` ならロックあり。404 ならなし)。ID 指定の読み取りなので、マッピングに依らず動く
  - 実行中のジョブの一覧:

    ```sh
    curl -X POST "<OpenSearch の URL>/<JOBS_INDEX_NAME>/_search" \
      -H 'Content-Type: application/json' \
      -d '{"query": {"bool": {"filter": [{"term": {"record_type": "job"}}, {"term": {"status": "running"}}]}}}'
    ```

    `jobs.json` は拡張済みで(9 章)、`record_type`・`status` で検索できる。**この curl の手順そのものは、実機では実行していない**。**拡張前に作った `loreley-jobs`(古いボリューム)では `record_type`・`status` が検索できず、0 件が返っても「実行中のジョブがない」とは言えない**(`down -v` で作り直すか、`GET .../_doc/<job_id>`(ジョブ ID が分かるとき)とロックの有無で確認する)

### 形式不正な記録の解消

`loreley-jobs`・`loreley-sources` の記録は Crawler だけが書くので、形式不正は通常起きない(外部からの改変かバグ)。起きたときは、fail-closed(削除・解放しない側)に倒れる。

- ロックが指すジョブ記録の `status` が形式不正だと、起動時の回復はそのロックを削除せず、ジョブ記録も変更せずに警告して続行する。管理者のロック解放も 409 `lock_in_use` になる。**解消手段は、OpenSearch で該当のジョブ記録(または孤児になったロック文書)を手で直す・削除すること**(ソース削除ジョブの再実行は解消手段にならない: ロックが残るので受付が 409 `lock_held` で拒否し、順 3 もジョブ記録・ロックを消さない。コード読みによる判断で、実機では未確認)
- `queued` の先頭のジョブ記録が形式不正だと、Job Runner はその例外をログに出して走査を続け、後続のジョブが実行されない(先頭ブロック)。該当の記録を手で直す
- 形式不正なデータソース設定は、クロールが `config_invalid` で `failed` になる。更新(`PUT`)で直せる場合がある(`status` と `connector_type` が読めるとき)

### ログ

標準エラー出力に `日時 レベル ロガー名 メッセージ` の形式で出す。

- **文書の本文・認証情報・`connector_config` の値・Indexer への要請の本文は出さない**。秘密値(`OPENSEARCH_PASSWORD`)は、メッセージに混ざっても伏せる(`***`)。識別子・パス・説明文は、切り詰めと制御文字のエスケープを通して出す
- アクセスログは、メソッド・**ルートのテンプレート**・ステータス・所要時間だけ(実際のパス(ID を含む)・本文は出さない)。`/healthz` のアクセスログは DEBUG(ヘルスチェックの間隔で、ログが増えすぎないため)
- `opensearch`・`opensearchpy`・`urllib3` のロガーは ERROR 以上しか出ない(ID を含む URL・本文を出さないため。`LOG_LEVEL=DEBUG` でも同じ)。失敗は、例外のクラス名・固定の理由名・発生箇所(`ファイル:行 関数名`)だけをログに出す(下の「クロールの処理対象」の WARNING は、整形した対象と説明文も出す)
- Scheduler の見送り(ロック保持中・メンテナンス中・削除中)は DEBUG。`INFO` では出ない

#### クロールの処理対象

`crawl` と Connector がクロールの実行中に出す行は、メッセージの先頭に `[job_id=… source_id=… stage=…] ` が付く。同時に出るほかのログと区別するために使う。`stage` は処理の段階で、`enumerate` は列挙、`fetch` は取得(段階の外の行には付かない)。ハートビート・Job Runner・Store 層の行には、この識別子は付かない。

```text
INFO loreley_crawler.connectors.web [job_id=J source_id=S stage=enumerate] 要求を送る: https://example.com/docs/index.html
INFO loreley_crawler.connectors.filesystem.enumeration [job_id=J source_id=S stage=enumerate] scanning a directory: path=.
INFO loreley_crawler.connectors.filesystem.fetch [job_id=J source_id=S stage=fetch] reading a file: path=documents/manual.pdf
WARNING loreley_crawler.crawl.fetch_stage [job_id=J source_id=S stage=fetch] document not registered because it is oversized: document_id=D target=big.pdf
```

**処理対象(INFO)**: 処理を始める前に出る。

- Web は、実際に送る要求ごとに 1 行(リトライの再送、リダイレクトの各段、robots.txt を含む)。取得で、列挙中に保持した内容を使う文書は、要求しないので行が出ない
- ファイルシステムは、走査するディレクトリと読み取るファイルごとに 1 行。パスは `root` からの相対パス(`root` 自身は `.`)

**WARNING の種類**

- 取得のスキップ(分類・試行回数・対象・説明)
- 原本サイズ超過(Crawler が検出したもの。スキップではない)
- 列挙中のスキップ(分類・連続の件数・対象・説明)。1 件につき 1 行
- 列挙の失敗(起点の失敗などで、列挙が終わったときだけ)
- ソースを開けない失敗(分類だけ。詳細はジョブ記録の `failure_detail`)
- 列挙中の、その他の 4xx(Web。文書にしない)

**止まっている対象の探し方**: 対象を持つ最後の INFO は、最後に処理を始めた対象を示す。その対象の通信・読み取りで止まっていれば、その行が最後の手がかりになる。ただし**手がかりであって確定ではない**。次のときは、別の処理をしていても新しい行が出ない。

- 待ち: 同じホストへの要求の間隔・`Crawl-delay`・`Retry-After`(Web)、リトライのバックオフ(取得のリトライは、待っていることを示す行が出ない)
- Indexer の応答待ち(開始通知・`last-seen`・バッチ登録・終了通知・ポーリング)と、OpenSearch の読み書き(ジョブ記録・スキップ記録など)
- ファイルシステムの列挙の再開: 列挙と取得はチャンクごとに交互に進む。一覧を読み終えたディレクトリの残りのエントリの判定(種別の判定、リンク先の `stat`・`realpath`)では行が出ないので、最後の行は前のチャンクの取得のままになる
- ファイルシステムの `root` の `stat`(開始時の確認と、`follow_symlinks=true` の列挙の始め)
- 保持した内容を使う取得と、取得した HTML の解析(Web)
- 最後の行が、対象を持たない INFO(「列挙を始める」、列挙の終了の件数など)のとき

`crawl started` の後に対象の行がないときは、ソースの設定の読み取り、ファイルシステムの `root` の確認、`follow_symlinks=true` の列挙の始めの `root` の `stat`、開始通知の応答待ちなどのどれかをしている。

**ログの量と、見えなくなるもの**

- INFO の行数は、要求・ファイル・ディレクトリの数に比例する。`LOG_LEVEL=WARNING` で処理対象の INFO を止められる
- `LOG_LEVEL=WARNING` では、`crawl started`・`crawl ended`(結果と失敗の理由)も出ない。`config_invalid`・識別子の衝突・件数の超過・Indexer 起因(`indexer_unavailable` など)などの失敗はログに残らないので、ジョブ記録(`status`・`failure_reason`・`failure_detail`。Admin View)で確認する

**見分けられないもの**

- URL のパス・ファイル名に書かれた秘密(トークンなど)は伏せられず、そのまま出る(URL のユーザー情報・クエリの値・パスのパラメータは伏せる)
- クエリだけが違う URL と、200 文字(ファイルシステムは `FS_MESSAGE_PATH_MAX_CHARS` の既定)で切れた長い URL・パスは、INFO では同じ表示になり区別できない(スキップ・原本サイズ超過の WARNING は `document_id` で区別できる)

## 7. テスト方針

単体テスト(`uv run pytest`)。結合テストは別(`tests/integration/crawler`。8 章)。

- 外部システムは**メモリ上の fake**に差し替える(`tests/fakes/`): OpenSearch(Repository。`create` と `if_seq_no` の楽観ロック、全件走査、バルク削除)、Indexer のクライアント、時計、FileSystem の OS 呼び出し(`FsOps`)。FileSystem は一時ディレクトリでも確認する。スレッドを使うテストは `Event`・固定時計・ゲートで決定的に書き、スリープに頼らない
- Indexer のクライアントは、**127.0.0.1 のローカル HTTP スタブ**で、DELETE のボディ(`lock`)が届くことなどの契約を確認する(`tests/infrastructure/indexer_client/`)。OpenSearch の実クライアントを通る経路(ログへの漏洩、失敗の分類)も、ローカルのスタブで確認する
- 起動順・API・停止は、FastAPI の `TestClient` と、`python -m loreley_crawler.main` の実プロセス(必須設定なし・整合性違反・到達不能な OpenSearch での異常終了、SIGTERM・SIGINT での終了コード 0 と停止処理)で確認する
- ログへの本文・秘密情報の漏洩(R11)は、センチネル文字列で全ロガーの出力と全エラー応答を検査する。依存ルール(module の R1〜R7・R10)は import を AST で検査する
- **skip の理由**: 次の 3 件は、**macOS(既定の大文字小文字を区別しない APFS)では skip になる**。ファイルシステムが、非 UTF-8 のファイル名、大文字小文字だけが違う名前、NFC と NFD の併存した名前を作れないため(skip メッセージに実測の理由が出る)。また、**root で実行すると、ファイルの権限エラーを再現できない 5 件が skip になる**(root は権限を無視するため)。skip 以外はすべて通ること
- **`LORELEY_REQUIRE_LINUX_NAMES=1`**: Linux 専用のテストが、環境の都合で黙って skip されないよう、skip でなく**失敗**にする(`=1` のとき、上の 3 件が作れない環境ではテストが失敗する。macOS で `=1` を付けると、3 件が失敗する)。CI や Linux では付ける

### Linux(Docker)でのテストの実行

macOS で skip になる 3 件を含めて検証するため、Linux のコンテナで、非 root(権限エラーのテストも走る)で実行する。リポジトリは `:ro` でマウントし、コンテナ内にコピーして使う(ホストを汚さない)。

```sh
cd apps/crawler
docker run --rm -e LORELEY_REQUIRE_LINUX_NAMES=1 -v "$PWD":/work:ro \
  python:3.12.16-slim-bookworm sh -c '
    set -e
    pip install -q --no-cache-dir --disable-pip-version-check --root-user-action=ignore "uv==0.13.7"
    mkdir /tmp/w
    cp -R /work/src /work/tests /work/pyproject.toml /work/uv.lock /work/.python-version /tmp/w/
    cd /tmp/w
    UV_PYTHON_DOWNLOADS=never uv sync --locked
    chmod -R a+rwX /tmp/w
    useradd -m tester
    su tester -c "cd /tmp/w && .venv/bin/python -m pytest -q -p no:cacheprovider -rs"
  '
```

`su tester` を外す(root のまま実行する)と、権限エラーの 5 件が skip になる。`:ro` でマウントするのは `apps/crawler` だけで、`pip install uv` に外部ネットワーク(PyPI)が要る。最終検証の結果は、作業記録 `agent_tasks/20261113_implement_crawler/0021-final-summary.md` にある。

## 8. fake だけでは検証できないこと(結合テストの結果と持ち越し)

**単体テストは fake・スタブ・一時ディレクトリで通っているが、次は実 OpenSearch・実 Indexer・実機のファイルシステム・実コンテナでしか確認できない。** 結合テスト(`tests/integration/crawler`。compose で OpenSearch・Indexer・Crawler を起動して行う。arch 12 章)を 2026-11-16 に OpenSearch 3.9.0 で実施し(13 件成功。その後テストを足し、2026-12-31 時点で 51 件で、全件成功。手順は `tests/integration/crawler/README.md`、結果は `docs/v0.x/test-results/crawler-integration.md`)、確認できた項目と、**未確認・未実施のまま残る項目**を分けて示す(項目別の判定の正本は結果記録の 4.3。同じ項目には同じ語を使う)。

**用語**: 未実施=テストを作っていない / 未確認=実機で見ていない(「一部確認」の項目の、見ていない部分にも使う)。

**実 OpenSearch が必要**

- `create`(存在しない場合だけ成功)と `if_seq_no`(読んだ版を条件にした置き換え・削除)の**並行時の原子性**(ロックの取得・解放、ジョブ記録の更新が依存する): **未実施**。通常経路(ロックの取得・解放、ジョブ記録の更新、設定の登録)は実機で動いた
- opensearch-py のクライアントの**スレッド安全性**(CM-U-1)。Job Runner・HTTP ハンドラ・Scheduler が Store 層のクライアントを共有し、ハートビートだけが専用のクライアントを持つ構成が足りているか: **未実施**(専用の確認はしていない。クロール中の同時動作でログに警告・エラーは出なかった)
- **10,001 件以上**の全件走査(PIT+`search_after`)・refresh の可視性・バルク削除の**部分失敗**(architecture 12章 #37)、PIT 期限切れの**実機の応答形**: **未実施**。fake は 10,000 件の上限・PIT・refresh の遅れを再現しない。小規模の走査(記録の整理・ソース削除の順 3)は実機で成功し、`allow_partial_search_results=false`・`allow_partial_pit_creation=false` のサーバー側の受理も、その成功から読み取れる(専用のアサートはない)
- 実環境の **date 型のソート・絞り込み**と、マッピング案(arch 3.1 の表。CA-P-49)との整合: **一部確認**。マッピングの型は確認し(`jobs.json`・`sources.json`)、`queued` のジョブの検出(`queued_at` 昇順)は動いた。降順ソート(直近のクロールの取得)と受付途中のロックの判定は、専用のテストがなく**未実施**
- fake の限界: メモリ上の Repository は、`document_id` を持たない同種の記録が 2 件以上あるときの `non_unique_sort`(実機の一意でないソート)を再現しない: **未実施**

**実 Indexer が必要**

- Status API の項目(`finish_received_at` の有無、`waiting_for` の出方)、終了通知の 409 の出方、実際のポーリング間隔(5 秒)・タイムアウト(30 分)の妥当性: **一部確認**。ポーリングで削除結果が終端になり `confirmed` になる通常経路は動いた。`waiting_for` の出方、終了通知の 409、既定の間隔・タイムアウトの妥当性は**未確認**(専用のテストを作っていない。テストは 2 秒・120 秒に短縮)
- バッチ登録の応答の `document_id` の照合(CM-U-3。Crawler の算出と Indexer の算出の一致): **確認**(ASCII のパスのみ。NFC・`\` などの特殊な名前は未実施)
- `FakeIndexerClient` の `delete_*` が `lock` の値を検証しない(実 Indexer はロックの所有を検証する): **一部確認**。ソース削除ジョブで、実 Indexer が `lock` を受理した。所有していない `lock` が拒否される側は、Crawler の結合テストでは**未実施**(Indexer 側は Indexer の結合テストにある)
- **件数照合の独立検証**(Crawler の `enumerated_count` と Indexer 側の N_seen + E_missing の一致): **確認**。3 つのクロール(5 == 5 + 0、2 == 1 + 1、4 == 4 + 0)で一致し、`validation_failed` にならなかった
- **起動時の整合性検査の統合部分**(architecture 12章 #39): Indexer の上限を超える値で起動が失敗する側と、上限ちょうどの値での通過(バッチ登録・`last-seen` が 400 にならないこと): **未実施**。compose の既定の値で、警告なしに起動できたことだけ確認した

**実機のファイルシステム(FileSystem Connector)**

- 実際の NFS/SMB での**errno・マウント外れの症状**(集合 T の妥当性)、`st_ino` の信頼性、取得中の変更の検出: **未実施**。Docker Desktop(macOS)の bind mount での列挙・取得は確認し、マウントの可視性の遅れは観測されなかった(10 回)。権限エラー(`fetch_permission_denied`・`skip` 記録)は**未実施**
- **ブロッキング I/O 中のスレッド挙動**(CFS-U-4): ハードマウントの停止などで Job Runner が戻らなくなっても、ハートビートが進み続けるか。**未実施**(結合テストを作っていない)。macOS・Linux コンテナ・NFS/SMB のいずれでも未確認。GIL を長く保持する処理の間のハートビートも同じ
- **実運用イメージの FS エンコーディング**(`python:3.12-slim-bookworm` では UTF-8): **一部確認**(非 ASCII のファイル名は未実施)。`:ro` マウントの実機での動作は、Docker Desktop(macOS)の bind mount で確認した(uid 10001 が 0644 / 0755 のファイルを読めた)

**実コンテナ・実 compose**

- **実 OpenSearch・実 Indexer に接続し、実行中のジョブがある状態での `docker stop`**: 猶予(`stop_grace_period`)を超えて SIGKILL されたときの挙動: **未実施**。所要時間は実測した(2026-12。10,000 件のクロール中の `docker stop` が約 6 秒で終了コード 0。1 台の開発用 Mac)。PID 1 の Linux コンテナでの SIGTERM は、fake のバックエンド・実 uvicorn で終了コード 0 を確認済み(6 章)
- **`/healthz` が `healthy` になること**: **確認**。実 OpenSearch・実 Indexer に接続して回復が終わり、`HEALTHCHECK` が `healthy` になった(compose で `interval` と `start_period` だけ上書きしても、イメージの `test` は保持される)
- 起動時の回復のうち孤児ロックの削除、ロック解放 API・取り消し API、定期起動(Scheduler)、10,001 件超の走査: 結合テストの対象外で**未実施**(`running` → `failed(crawler_restart)` は、途中再開の結合テストの `SIGKILL` で確かめる)

## 9. 前提作業(別タスクで実施)

本タスクは `apps/crawler/` の実装で、次は**別タスク**(infra の前提作業)として行った。実装時点では未着手だったが、2026-11-16 のタスク `20261116_create_it_for_crawler` で、下表の「済み」の項目を実施した。「未対応のまま」「未決のまま」の項目は残っている。

| 項目 | 状況 |
| --- | --- |
| **`loreley-sources` の索引定義** | **済み**。`infra/opensearch/schema/sources.json`(`dynamic: strict`。項目は arch 3.1・3.2)と、`init-indices.sh` の `create_index_if_absent`・索引名の環境変数 `SOURCES_INDEX_NAME`。実機でマッピングと、Crawler の書き込み(当時は 9 項目。`description` の追加で 10 項目)が受理されることを確認した。`description`(`text`・`index: false`)は、タスク `20261202_add_datasource_description` で追加した。`registration_id`(`keyword`)は、新規の登録のたびに作る乱数で、更新・状態変更では保つ。`api` が利用者の閲覧権限をこの値に結び付ける(認証・認可の設計書 3.3。API の応答には含めない) |
| **`loreley-jobs` の定義の拡張** | **済み**。Indexer が読む 4 項目(型は不変)に、`record_type`・`source_id`・`status`・`queued_at` など(arch 3.1 の表)を追加(`dynamic: false` のまま)。Indexer の結合テスト 40 件も通る |
| **既存の環境への反映** | **対応済み**(`loreley-jobs`・`loreley-sources`)。`init-indices.sh` は索引を作り直さないが、`loreley-jobs` と `loreley-sources` には `extend_mapping`(`PUT _mapping`)で、スキーマファイルにあって索引にない項目を足す。既存環境では、更新後に `opensearch-init` を再実行する。**再実行しないと、`loreley-sources`(`dynamic: strict`)に `description`・`registration_id` が無いため、登録(と説明つきの更新)が 500 になる**(OpenSearch の 400 拒否からの導出。Crawler が 500 を返すことまでは実機で確認していない)。`extend_mapping` の実機確認は済み(`tests/integration/crawler/test_01_startup.py` の新規テスト。旧定義の strict の `loreley-sources` が説明つきの書き込みを 400 で拒否し、`init-indices.sh` の再実行で `description` が `text`・`index: false` で足され、strict のまま、説明つきの書き込みが 201 で通る。2026-12-02) |
| **compose の `crawler` サービス** | **済み**。`deploy/compose/compose.yaml`: イメージの `HEALTHCHECK`(`start-period` 180 秒)を継承、`stop_grace_period: 30s`、検索対象ディレクトリの `:ro` マウント(`CRAWLER_DOCUMENTS_DIR`)、Indexer の上限 6 項目を Indexer と Crawler に同じ変数で受け渡し(4 章)、`JOBS_INDEX_NAME` を Indexer・`opensearch-init`・Crawler で同値、ループバックのみ publish。実行中のジョブがある状態での `docker stop` は未実施(8 章) |
| **OpenSearch の `action.auto_create_index` の無効化の判断** | **未対応のまま**。OpenSearch 3.9.0 は、存在しない索引への書き込みで索引を自動作成する(実機の使い捨て確認)。Crawler は索引を作らない前提のため、`opensearch-init` が作る前に Crawler が書くと、意図しないマッピングで索引ができうる(compose では `opensearch-init` の完了を待つので、通常は起きない)。無効化するかは infra 側の判断 |
| **結合テスト**(8 章) | **済み**(`tests/integration/crawler`。51 件。2026-12-31 に全件成功)。未確認の項目は 8 章 |
| メンテナンスフラグの書き込み手段の確定(arch U-24) | **未決のまま**。現状は 6 章の手動手順(承認済みの案) |

拡張前の `jobs.json`(4 項目だけ)や、`loreley-sources` の索引がない状態で Crawler を動かしたときの挙動は、実機では確認していない(拡張後の定義で結合テストを行ったため)。

## 10. 既知の限界・運用に影響する承認済みの案と未決の挙動

**既知の限界**(いずれも、安全側に倒れるか、通常の運用では起きない)

- **リクエスト本文のサイズの上限は 10 MiB(仮値)**: ユーザー指示(2026-11-16「一旦 10M にしておこう」)で決まった(crawler-api 3.2・CAPI-P-29。「10M」は 10 MiB と解釈)。超過は 413 ではなく 400 `invalid_request`(`details` なし)。設定にはせず固定の定数(`api/request_body.py`)。変えるときは設計書の改版が先
- **ソース削除の途中で設定だけが失われたとき(競合・手作業の削除。滅多に起きない)**: 専用の復旧手順は置かない(ユーザー判断 2026-11-16。CA-U-20 を解消)。競合で受付の後に設定が消えた場合、ジョブは順 1〜4 を進めて成功する。受付は設定がなければ拒否するので再実行はできず、Indexer 側にデータが残ったときは、同じ `source_id` で設定を登録し直してソース削除ジョブを起動する(受付の条件からの導出。実機では未確認)か、Indexer 側のデータを手で削除する
- **glob 照合の最悪入力**: `include_patterns`・`exclude_patterns` の照合は多項式時間だが、細工した最悪の入力(1024 バイトのパターンと 4096 バイトのパス)で 0.2〜0.5 秒/件/パターンかかる。100 パターンを細工した場合に限り影響する。パターンは管理者が設定する値(0009)
- **終了通知 `failed` は、Store 層が使えないと送れない**: 終了通知の内容は、最初の送信の前に Store 層へ保存する。Store 層が使えないと保存できず、送れない。最終状態を記録できなかったジョブは、次回の起動時の回復まで `running` のまま残る(0014 §7)
- **回復中(`uvicorn.run` の前)の SIGTERM**: 停止処理を通らず、プロセスがそのまま終わる(`main.py` の docstring)。回復は冪等で、`running` のジョブは次回の回復が `failed(crawler_restart)` にする
- **ロック解放の応答喪失・ロックのない `running` ジョブ**: 管理者のロック解放で、削除の応答が失われると `released` の真偽が曖昧になりうる(孤児ロックのとき)。ロックを削除した後でジョブの更新が Store 異常で失敗すると、ロックのない `running` のジョブが次回の起動時の回復まで残る(ロックがないのでそのソースは新規に受け付けられる。0011 §7)
- **読めないディレクトリが続くと失敗する(ファイルシステム)**: 列挙で読めないディレクトリは飛ばして続けるが、間に読めるディレクトリ(先を読めたリンクを含む)を挟まずに 20 個(`CONSECUTIVE_SKIP_LIMIT`)続くと、ジョブは `failed`(`enumeration_failed`)になり、何も削除しない。`exclude_patterns` で除く。一時的なエラーは、飛ばす前に再試行する(OS の呼び出し 1 回につき最大 3 回まで試し、再試行は 1 回の列挙で合計 100 回まで)。再試行の間は、新しいログの行が出ない
- **ディレクトリ以外の失敗(ファイルシステム)**: リンク先を判定できないエントリも飛ばし、連続の件数に入る。走査中に `root` が読めなくなったときと、Crawler の資源の不足(`EMFILE` など)は、飛ばさずにジョブの失敗にする
- **一覧の上限**: 実行中ジョブとロックの一覧は 10,000 件に達すると例外になる(`lock_list_truncated` など。想定規模では起きない。0011 §7)
- **`ttl`・`min_delete_count` の範囲**: 設計書は値の範囲を検証しないとしており、`api` は型(整数)だけを検証する。int64 を超える整数は、400 ではなく Store 層の書き込み失敗(500)や Indexer 側の 400 になりうる(0012 §1)。ユーザー判断(2026-11-16)で、範囲外になるケースは考えない(検証を足さない。CAPI-U-11 を解消)
- **終了通知の ID 一覧による記録の肥大**: `finish_notice`(ID 一覧を含み、最大約 8,000〜10,000 件の SHA-256)をジョブ記録に 2 回書く。HTTP API の応答には ID 一覧を含めない(0015 §6)
- **`non_unique_sort`**: 同じソース・同じ種別で `document_id` を持たない記録が 2 件以上あると、ソース削除の順 3 の走査の並べ替えが一意にならず、`failed(internal_error)` になる(安全側。`jobs/records/purge.py`)。メモリ上の fake は再現しない(8 章。0010・0016 §4-3)

**運用に影響する、承認済みの案と未決の挙動**(承認済みの案を変えるにはユーザー判断が要る。未決のものは変わりうる)

- **`source_id` の文字種**: 半角英数字で始まり、半角英数字・`.`・`_`・`-` だけ、256 バイト以内(承認済みの案。CAPI-P-15。CAPI-U-4 は文字種について案どおり承認)。これ以外の `source_id` は 400
- **`external_id` の衝突**: 規則適用後の `document_id` が同じで、元の `external_id` が異なる文書があると、ジョブは `failed`(`external_id_collision`)になる(承認済みの案。CA-P-24。CA-U-6 は案どおり承認)
- **データソース設定の取得・一覧**の経路は未決(CAPI-U-2)
- **メンテナンスフラグの書き込み手段**(6 章)は未決(arch U-24)、**停止時の扱い**(6 章。CM-U-4)は承認済みの案、**定期起動の周期の形式**(CA-U-8)は、ユーザー回答 2026-11-16 で cron 式に変更(設計書の改版は別担当)

## 11. Web Connector

`connector_type` が `web` のデータソースは、起点の URL からリンクをたどって、範囲内の HTML・テキスト・Markdown・PDF・Word・Excel・PowerPoint(`.docx`・`.xlsx`・`.pptx`)・CSV・TSV を取り込む(形式の判定は 11.1)。設計の正本は `docs/v0.x/system-design/crawler/connector/connector-web-v0.x.md`(版番号が最大のもの。以下 web。v0.5 以降は v0.4 への追補なので、組で読み、食い違う箇所は版番号が大きいものを正とする)。

- 対象は、**認証なしでアクセスできる HTTP・HTTPS のサイト**だけ。JavaScript は実行しない
- データソースを登録できる人は、信頼できる人に限る。Crawler から届くホストに、登録した人が接続させられる(11.6 の最初の項目)
- 登録は、Admin View(「データソースを登録」で種別「Web サイト」を選ぶ)・Admin API・Crawler の HTTP API のいずれかで行う

### 11.1 登録とクロール

同梱の compose では、`web` サービス経由の Admin API に登録する。`admin` ロールでのログインが要る(先にブラウザで初回のパスワード変更を済ませる)。書き込みには `Origin` も要る。

```sh
# ログインして、セッションの Cookie をファイルに保存する(終わったら消す。パスワードはシェルの履歴に残る)
curl -c ~/loreley-cookies.txt http://127.0.0.1:8090/api/auth/v1/login \
  -H 'Origin: http://127.0.0.1:8090' -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<パスワード>"}'

curl -X POST -b ~/loreley-cookies.txt http://127.0.0.1:8090/api/admin/v1/sources \
  -H 'Origin: http://127.0.0.1:8090' -H 'Content-Type: application/json' -d '{
  "source_id": "wiki",
  "connector_type": "web",
  "connector_config": {"start_urls": ["https://wiki.example/docs/"]},
  "ttl_days": 7,
  "ratio_threshold_percent": 20,
  "min_delete_count": 10,
  "schedule_cron": "0 2 * * *"
}'
curl -X POST -b ~/loreley-cookies.txt -H 'Origin: http://127.0.0.1:8090' \
  http://127.0.0.1:8090/api/admin/v1/sources/wiki/crawl-jobs

rm ~/loreley-cookies.txt
```

`connector_config` の項目は次のとおり。登録時の違反は `config_invalid`(`{項目名}: {違反の種類}`。値は返さない)になる。

| 項目 | 必須 | 既定 | 内容 |
| --- | --- | --- | --- |
| `start_urls` | ○ | | 巡回の起点(1〜20 件)。`http`・`https` の絶対 URL。ユーザー情報(`user:pass@`)、フラグメント、空白、セッション ID や認証値のパラメータは含められない |
| `include_prefixes` | | 起点から導出 | 範囲に含める URL の接頭辞(50 件まで)。指定すると、導出した既定を**置き換える**。`[]` は省略と同じ |
| `exclude_prefixes` | | `[]` | 範囲から除く接頭辞(100 件まで)。包含より優先する |
| `login_url_prefixes` | | `[]` | ログイン画面の URL の接頭辞(20 件まで)。ここへの転送は、説明文が「ログイン画面へ転送された」になる(起点の URL ならジョブの失敗、それ以外はそのページのスキップ) |
| `request_interval_seconds` | | `1.0` | 同じホストへの要求の最小間隔(0.5〜60) |
| `max_pages` | | `10000` | 1 回の列挙で要求する範囲内の URL の数の上限(1〜100,000)。達すると、そこで打ち切って成功にする(11.2) |
| `obey_robots` | | `true` | robots.txt・`<meta name="robots">`・`X-Robots-Tag` に従うか。`false` はサイトの管理者の了解を得て使う |

**対象の形式**: 応答の `Content-Type` で判定する。`Content-Type` がない・`application/octet-stream`・`text/plain` のときだけ、URL のパスの拡張子(`.md`・`.markdown`・`.html`・`.htm`・`.txt`・`.pdf`・`.docx`・`.xlsx`・`.pptx`・`.csv`・`.tsv`)で補正する。CSV の別名(`application/csv`・`text/comma-separated-values`)は `text/csv` にする。HTML・テキスト・Markdown・CSV・TSV は UTF-8 に変換し、PDF と Office 文書は変換しない。

- それ以外の `Content-Type` は拡張子があっても対象にしない。たとえば `.docx` が `application/zip`、`.csv` が `application/vnd.ms-excel` で返るサイトは取り込めないので、サーバ側で正式な MIME を返すようにする。ファイル名が `Content-Disposition` にしかないダウンロード用の URL も、`Content-Type` が `application/octet-stream` なら対象外。
- **既存のデータソースへの影響**: 設定を変えなくても、次のクロールから上の新しい形式が取り込まれ、要約が有効なら本文が LLM に送られる(取り込みたくないものは `exclude_prefixes` で範囲から外す)。`text/plain` で返る `.csv`・`.tsv` は、これまでテキストとして登録していたので、`updated` になる。

**範囲の決まり方**: `include_prefixes` を省くと、起点のパスのディレクトリが範囲になる。`/docs/index.html`・`/docs/`・`/docs` はどれも `/docs/` 配下。拡張子のないページ(例: `/wiki/Main_Page`)を起点にすると、その配下だけが範囲になるので、兄弟のページも含めるには `include_prefixes` に `/wiki/` までを指定する。接頭辞にクエリは書けない。画像・CSS・JavaScript・圧縮ファイルなどの拡張子は、要求せずに範囲外にする。サイトマップは使わない。

**URL と文書の同一性**: 文書の識別子は正規化した URL で、表記が違うだけの `/docs` と `/docs/`、`?a=1&b=2` と `?b=2&a=1`、`/docs/` と `/docs/index.html` は、サイトが転送でまとめない限り**別の文書**になる。セッション ID(`jsessionid`・`phpsessid`・`sid`・`sessionid`・`session_id`・`session`・`cfid`・`cftoken`)は除いて扱う。認証値を含みうるパラメータ(`token`・`password`・`signature`・`x-amz-*` など。一覧は web 10.1)を持つ URL と、クエリの `;` を含む部分にセッション ID がある URL は要求せず、件数をジョブの警告 `secret_urls_excluded` に残す。

### 11.2 失敗と削除

列挙の途中で「存在する・しない」を判定できないページは、起点かどうかで扱いが変わる。主な例は、接続の失敗・タイムアウト・429・5xx(列挙中の Connector 内のリトライの後)、401・403、範囲外への転送、リダイレクトのループ、robots.txt を取得できない、解析できない HTML。

- **起点の URL**(`start_urls` のどれか)で起きたときと、起点以外の失敗が連続して上限(`CONSECUTIVE_SKIP_LIMIT`。既定 20)に達したときは、ジョブは `failed` になり、**何も削除しない**
- **起点以外のページ**は、そのページをスキップして続ける。スキップだけならジョブは `succeeded` で、件数・分類・例がジョブの警告 `enumeration_errors_skipped` に残る。**スキップしたページと、そこからしかたどれないページは、以前に取り込んでいれば、期限(TTL)の後に削除されうる**(削除の割合のしきい値と最小件数は働く)
- Crawler の資源の不足(`EMFILE` など、名前解決のスレッドの上限)は、起点以外のページで起きてもスキップにせず、ジョブの失敗にする
- 起点と別のオリジンの robots.txt を取得できないと、そのオリジンの URL ごとに取り直してスキップする。これらは要求した URL の数に数えないので、`max_pages` では要求の数と実行時間が抑えられない。正常なページと交互に現れると連続の上限にも達しないので、`exclude_prefixes` などで範囲から外す

404・410、対象外の形式、robots の拒否、`noindex` は「文書にしない」で(スキップに数えない)、以前に取り込んだ文書は期限(TTL)の後に削除される。列挙の後の取り直しで `noindex` が見つかった文書は、登録せずに `fetch_not_found` にする。

- 毎回 403 を返すページや、意図して範囲外へ転送するページは、`exclude_prefixes` で除くと、スキップの件数を減らせる(対象の URL は、ジョブの警告の例と Crawler のログに出る)
- 1 回のクロールは、要求の数 ×(間隔 + 応答時間)かかる(5,000 ページで約 2 時間の見積もり。実測ではない)。定期起動の間隔と TTL は、これより十分長くする(例: 1 日ごとのクロールに TTL 7 日)
- `start_urls`・`include_prefixes`・サイトのホスト名やスキームを変えると、文書の識別子が変わる。旧 URL の文書は TTL の後に削除され、その間は新旧が二重に検索される。範囲を狭めると、外れた文書が削除される

**`max_pages` での打ち切り**: 要求した URL の数(robots.txt、転送の各段、リトライは数えない)が `max_pages` に達し、まだ要求していない URL が残るときは、失敗にせず、そこで列挙を打ち切る。ジョブは `succeeded`(識別子エラーがあれば `partially_succeeded`)になり、ジョブの警告 `page_limit_reached`(`max_pages`)が残る。見つけた URL の数は、上限にも失敗の条件にもしない。

- 打ち切るまでに列挙した文書は登録する。削除も通常の成功と同じように行うので、**上限の外の文書は登録されず、以前に登録していれば期限(TTL)の後に削除されうる**(削除の割合のしきい値と最小件数は働く)
- 残りが robots で拒否される URL だけでも、警告が出ることがある。起点の数が `max_pages` を超えるときは、先頭から `max_pages` 件だけを要求し、残りの起点の設定の誤りはそのクロールでは現れない
- 想定より早く警告が出たら、URL が際限なく増えるページ(カレンダー、検索結果など)を疑い、`exclude_prefixes` で除くか、`max_pages` を上げる

### 11.3 環境変数

接頭辞は `LORELEY_CRAWLER_`(表では省略)。違反は起動に失敗する。1 ページの本文の上限は、専用の変数はなく `MAX_RAW_BYTES`(4 章)を使う。

| 環境変数 | 既定 | 範囲 | 内容 |
| --- | --- | --- | --- |
| `WEB_USER_AGENT` | `Loreley-Crawler/0.1` | 印字できる ASCII 1〜200 文字 | `User-Agent`。robots.txt のグループは製品トークン `Loreley-Crawler` で照合する |
| `WEB_CONNECT_TIMEOUT_SECONDS` | `10` | 1〜60 | TCP 接続の待ち |
| `WEB_READ_TIMEOUT_SECONDS` | `30` | 1〜300 | 受信が止まってからの待ち |
| `WEB_REQUEST_DEADLINE_SECONDS` | `120` | 10〜600 | 1 要求の全体の期限 |
| `WEB_DNS_TIMEOUT_SECONDS` | `10` | 1〜60 | 名前解決の待ち |
| `WEB_MAX_REDIRECTS` | `5` | 0〜10 | リダイレクトの最大回数 |
| `WEB_RETRY_MAX_ATTEMPTS` | `3` | 1〜5 | 列挙中の要求の試行回数(最初の 1 回を含む) |
| `WEB_RETRY_BACKOFF_INITIAL_SECONDS` / `WEB_RETRY_BACKOFF_MAX_SECONDS` | `1` / `30` | 0.1〜10 / 1〜120 | 列挙中のリトライの待ち |
| `WEB_RETRY_AFTER_MAX_SECONDS` | `120` | 1〜3600 | 従う `Retry-After` の上限 |
| `WEB_ENUMERATION_RETRY_BUDGET` | `100` | 0〜10,000 | 1 回の列挙のリトライの総数。使い切った後は、再試行せずに失敗とする(起点以外はスキップ。使い切ったこと自体では、ジョブを失敗にしない) |
| `WEB_CRAWL_DELAY_MAX_SECONDS` | `30` | 1〜600 | 従う `Crawl-delay` の上限 |
| `WEB_ROBOTS_MAX_BYTES` | `524288` | 65536〜4194304 | robots.txt を読む上限 |
| `WEB_CONTENT_CACHE_MAX_BYTES` | `33554432` | 0〜536870912 | 列挙で読んだ HTML を取得まで保持する上限 |
| `WEB_CA_BUNDLE_PATH` | 未設定 | 読める絶対パス | 社内 CA の証明書(PEM)。システムの信頼ストアに追加する。証明書の検証は無効にできない |
| `WEB_DENIED_NETWORKS` | 空 | CIDR のカンマ区切り 100 件まで | 固定の拒否範囲に追加して、接続を拒否する範囲 |
| `WEB_REQUIRE_SELF_IN_DENIED_NETWORKS` | `false` | 真偽値 | `true` のとき、このホストのアドレス(ループバックを除く)が 1 つも `WEB_DENIED_NETWORKS` に入らなければ起動しない |
| `WEB_MAX_PENDING_DNS_THREADS` | `4` | 1〜32 | 期限切れの後も残る名前解決のスレッドの上限。上限に達すると、特定のホストの名前解決が遅いだけでも、列挙が失敗しうる(スキップにしない) |

### 11.4 接続先の拒否

次の範囲には接続しない(設定では外せない)。`127.0.0.0/8`・`::1`、`169.254.0.0/16`・`fe80::/10`、`0.0.0.0/8`・`::`、`100.64.0.0/10`、マルチキャスト、`255.255.255.255`、クラウドの特別なアドレス(`168.63.129.16`、`192.0.0.0/24`、`fd00:ec2::254`、`fd20:ce::254`、`fd00:c1::a9fe:a9fe`)、埋め込みの IPv4 を確実に取り出せない IPv6(`64:ff9b:1::/48`、`2001::/32`、`::/96`)。

**プライベート IP(10/8・172.16/12・192.168/16・fc00::/7)は拒否しない**(社内サイトのため)。Crawler と同じネットワークにある内部のサービス(OpenSearch・Indexer など)は、そのネットワークの範囲を `WEB_DENIED_NETWORKS` に指定して拒否する。

- 同梱の compose は指定済みで、`WEB_REQUIRE_SELF_IN_DENIED_NETWORKS=true` も有効にする。変え方と更新の手順は `deploy/compose/README.md` の「内部ネットワークと Web Connector」
- ほかの方法で動かす場合は、`WEB_DENIED_NETWORKS` を自分で設定する。`WEB_REQUIRE_SELF_IN_DENIED_NETWORKS=true` にすると、指定した範囲と実際のネットワークのずれを起動時に検出できる。自分のアドレスは、自分のホスト名を解決して調べる(ホスト名がループバックにしか解決されないホストでは起動しない)

### 11.5 更新とロールバック

- **デプロイの順序**: Indexer を先に更新し、戻すときは Crawler を先に戻す。古い Indexer は、更新日(`Last-Modified`)のないページを含むバッチを 400 で拒否する
- **版を戻す手順**: (1) Web のソースの定期起動を止める(`schedule_cron` を `null` にする)。索引から消すなら、ソースを削除する。(2) 実行中の Web のクロールを取り消す。(3) Crawler を戻し、必要なら続けて Indexer を戻す。戻した後に残った Web のソースの文書は検索に残り、手動のクロールは `config_invalid` で失敗する(削除は起きない)。そのソースの更新は 500 になりうる

### 11.6 既知の制約

**接続先と秘密情報**

- **Docker Desktop では、Web のソースからホストのサービスに接続できる**。`host.docker.internal`(192.168.65.x など)を経由すると、ホストの `127.0.0.1` にだけ公開したポートにも届く。固定の拒否範囲でも compose のサブネットでも防げない。ホストに公開した OpenSearch(認証なし)の索引一覧が検索索引に入ることを実測した(compose が OpenSearch をホストに公開していたときの測定。今は公開しないが、手元で publish した OpenSearch やホストのほかのサービスには届きうる)。データソースを登録できる人を信頼する前提とする。範囲を足して狭める手順は `deploy/compose/README.md`
- 固定の拒否範囲は外せない。`100.64.0.0/10` を社内網に使う環境(一部の VPN など)のサイトは取り込めない
- `?key=<値>`・`?auth=<値>` で秘密を渡す URL は範囲内になり、索引とジョブ記録に残りうる(`key`・`auth` はページの識別に使うサイトがあるため)
- パスに埋め込まれたトークン(`/share/<token>/`)は判別できない。`exclude_prefixes` で除く。設定値に書くと、そのまま保存される
- クエリの `;` を含む部分にセッション ID がある URL(`?a=1;jsessionid=x`・`?session=x;a=1`)は、除いて扱うことができないので、要求しない(`;` が区切りかどうかはサーバによる。設定値は登録時に拒否する)。こうしたリンクだけでたどれるページは取り込めない。サイトがこうした URL へ**転送**する場合は、範囲外への転送になり、転送元のページをスキップする(転送元が起点の URL のときは、クロールが失敗し、何も削除しない)。起点以外の転送元は `exclude_prefixes` で除くとスキップを避けられる(起点のときは、別の起点を指定する。`exclude_prefixes` にクエリは書けない)

**取り込みと削除**

- 発見した URL と文書の状態は、状態の索引 `loreley-crawl-state`(OpenSearch)に保存し、Crawler のメモリには上限つきの列とキャッシュだけを置く。見つけた URL が増えても、ピーク RSS は比例して増えない(合成サイトの計測で、発見 1 万 URL で約 77 MiB、30 万 URL で約 91 MiB。`docs/v0.x/test-results/crawler-performance.md`)
  - 件数に比例してメモリに残るのは、終了通知に載せるスキップ・原本サイズ超過の文書の ID と、(ファイルシステムの)1 ディレクトリ内の一覧。Web は、1 ページのリンクの一覧がそのページのリンクの数に比例する(数に上限はない)
  - 状態の索引は、見つけた URL の数に比例して大きくなり、完了の後の掃除で消える(計測では 30 万 URL で最大約 84 MiB。URL が長いと増える)
- 次の場合は、ページ(と、そこからしかたどれないページ)が静かに列挙から外れ、TTL の後に削除されうる
  - 起点以外のページが 400・405・406・414・451 などの 4xx を一時的に返す(WAF など)
  - 起点以外のページの転送先が robots.txt で拒否されている(ジョブは失敗にしない)
  - ページが、200 で「見つかりません」やログイン画面を返すようになる(検知できない。削除の割合しきい値が最後の防御になる)
- 起点の URL が文書にならない応答(範囲外への転送、robots の拒否、404 など)を返すと、ジョブは失敗する
- TLS の終了の通知(close_notify)を送らないサーバが、本文の長さを示さずに応答すると、途中切断とみなす(起点以外はそのページのスキップ、起点はクロールの失敗)
- 平文の HTTP で本文の長さを示さない応答は、途中で切れても検知できない。切れた先のリンクの文書が削除されうる
- 閉じられていないコメント・`<script>`・属性値の引用符で HTML の後ろが読めなくなっても、検知できない
- タグの入れ子が約 256 段に達するページ(`<div>`・`<span>`・`<b>` などの閉じ忘れの積み重ねを含む)や、大きなテキストの塊が合計約 10 MB を超えるページは解析が打ち切られ、起点以外はそのページのスキップ、起点はクロールの失敗になる。`exclude_prefixes` で除く

**文字コードと未対応の機能**

- 文字コードの宣言がない EUC-JP の一部(かな中心の短い文など)は、文字化けのまま索引化されうる。機種依存文字(①・㈱ など)を含む EUC-JP のページは、本文の抽出に失敗することがある
- 宣言が ISO-8859-1・windows-1252 のページは、UTF-8・CP932 として読む。実際に windows-1252 の非 ASCII を含むと、文字化けか抽出の失敗になる
- 認証、JavaScript の描画、サイトマップ、プロキシ、IDN(非 ASCII)のホスト名、条件付き要求による差分クロール、並列の取得は未対応
- セッション ID の名前(`sid`・`session` など)を別の意味で使うサイト(`?session=2024` など)では、別のページが 1 つにまとまり、片方しか取り込めない。一覧は設定で変えられない
