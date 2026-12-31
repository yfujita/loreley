# 結合テスト(Admin API・Search API)

compose で起動した**実 OpenSearch・実 Indexer・実 Crawler・実 api(Admin API・Search API)・実 web(Nginx)**に対して、ホストの pytest から実行する結合テスト。テストは Admin API(`127.0.0.1:8080`、`/api/admin/v1`)と Search API(同じ `api` の `/api/search/v1`)の HTTP を呼び、必要に応じて OpenSearch を直接読んで期待値を独立に計算し、API の応答と突き合わせる。Search のシナリオ(SIT-80 以降。`test_80_search.py`)は、検索インデックスへ**合成文書を直接書く**ので、書き込み先を専用スタックに限る安全条件がある(「合成文書の安全条件」)。障害系では、`docker compose -p loreley-it stop/start` で Crawler・Indexer・OpenSearch・web を止めて戻す。

> **確認状況**: 実行結果(passed 件数・所要時間・環境・観測値)は、Admin API は [docs/v0.x/test-results/admin-api-integration.md](../../../docs/v0.x/test-results/admin-api-integration.md)、Search API は [docs/v0.x/test-results/search-api-integration.md](../../../docs/v0.x/test-results/search-api-integration.md)に書く。この文書には書かない。
> macOS(x86_64)・compose v2.3.3・uv 0.13.8 でのみ確認した。Linux ホストなどは未確認。
> 2026-11-26 に、実行スクリプトを共通化し排他ロックなどを入れた版で再実行し、23 passed(終了コード 0、実行後の残骸なし。同環境。詳細は結果文書の 10 章)。

## 目的

Admin API の単体テストは、OpenSearch・Crawler・Indexer を fake やローカルのスタブに差し替えている。この結合テストは、単体テストでは確認できない次の点を実機で確かめる。重複を避けるため、入力検証の全パターン・エラーコードの全分岐・`lock_state` の全分岐・タイムアウトと再試行などは単体テストに任せ、ここでは再検証しない。

- 実 Crawler への中継(登録・更新・クロール起動・ソース削除・取消・ロック解放)と、実 Crawler・Connector が返す応答の形
- 実 OpenSearch に対するクエリ(集計・`top_hits`・`mget`・`msearch`・`ids`・並べ替え・`from`/`size`・`cat.*`)の妥当性。OpenSearch を直接読んだ独立計算の期待値と照合する
- 実行中ジョブがロックを持つ間の状態(EP-02 の `lock`、EP-09 の実行中ジョブ、409 `lock_held`・`lock_in_use`)と、取消・ロック解放
- EP-15(OpenSearch へのリクエスト送信)が、実 OpenSearch の GET・HEAD の応答(JSON・`_cat` のテキスト・4xx・1 MiB 超の切り詰め・NDJSON の `_msearch`・副作用のある GET)を写し、GET・HEAD 以外とパスの違反が OpenSearch に届かないこと
- compose が渡す共通変数・索引名・`web` の確認先 URL が api に届き、api が実 `web` の `/admin/` を確認できること
- Crawler・Indexer・OpenSearch・web の停止中の応答(読み取りの継続・書き込みの失敗・部分失敗・EP-13 の `web` の異常)と、復旧後の動作
- Search API(SEP-01〜03)の、実 OpenSearch に対するクエリの意味(AND・`cross_fields`・フレーズ加点・並び・`source_ids`・`total` が 10,000 超でも正確・窓の上限)、ハイライト(`digest`)、取得の切り出し、SEP-03 の独立計算と Admin の EP-01 との一致、実パイプラインで索引した文書の検索(NFD のファイル名が NFC の `title` になること)、Crawler・Indexer の停止中も Search が動くことと OpenSearch の停止中の 503

## 前提

| 項目 | 内容 |
| --- | --- |
| Docker | Docker と docker compose v2(確認した版: compose v2.3.3)。デーモンが起動していること |
| uv | 必要(確認した版: uv 0.13.8)。`tests/integration/api/uv.lock` で依存(`pytest`・`httpx`。dev に `ruff`)を固定している。依存を変えたら、`tests/integration/api` で `uv lock` を実行して更新する |
| メモリ | Docker に**約 4GB 以上**を推奨(5 サービスが常駐する。`opensearch-init` は完了後に終了する)。この IT での Docker VM のメモリは**未記録**(既存の結合テストは約 3.8GiB で成功した)。ほかの重いコンテナを同時に動かさない。メモリ使用量は測定していない |
| ポート | ホストの `9203`(OpenSearch)・`8000`(Indexer)・`8001`(Crawler)・`8080`(api)・`8090`(web)が空いていること。すべて `127.0.0.1` だけに publish する。テストが接続するのは `8090` を除く 4 つ。`8090` を固定するのは、compose のマージは `ports` を消せず、本番用の `compose.yaml` の `web` の publish が IT でも有効になるため(`api` の `8080` は `compose.test.yaml` だけが publish する)。**スクリプトは 5 つのポートと、テストの接続先 URL(`LORELEY_IT_*_URL`)を `8090` を除く 4 つに固定**し、`deploy/compose/.env` やシェルに残った環境変数の値では変えられない(別の環境に書き込まないため)。pytest を直接実行して別のポートにしたときだけ、`LORELEY_IT_OPENSEARCH_URL`・`LORELEY_IT_INDEXER_URL`・`LORELEY_IT_CRAWLER_URL`・`LORELEY_IT_API_URL` でテストの接続先を合わせる |
| 索引名 | スクリプトは `LORELEY_JOBS_INDEX_NAME`・`LORELEY_SOURCES_INDEX_NAME`・`LORELEY_DELETIONS_INDEX_NAME`・`LORELEY_SEARCH_INDEX_ALIAS` を既定値(`loreley-jobs`・`loreley-sources`・`loreley-deletions`・`loreley-documents`)に固定する。手動で起動して索引名を変えたときは、**同じ環境変数を pytest にも渡す**(未指定は既定値) |
| ネットワーク | 初回は、ベースイメージ・OpenSearch のイメージ・Python の依存・npm の依存を取得し、`apps/api`・`apps/crawler`・`apps/indexer`・`apps/web` をビルドする。**`web` は実物のビルド(`apps/web` の Docker ビルド。npm レジストリへの接続が要る)が前提**で、IT はフロントエンドのビルドに依存する |

Linux の `vm.max_map_count` と SELinux(bind mount のラベル)は未確認(`deploy/compose/README.md` の前提を参照)。

**Crawler・Indexer・MCP の結合テストと同時に実行できない**: 4 つの結合テストは、compose のプロジェクト名(`loreley-it`)と OpenSearch のポート(9203)が同じため、同時には実行できない。排他ロックで同時実行を拒否する(「実行方法」の「結合テスト同士は同時に実行できない」)。テスト用の上書き(`compose.test.yaml`)もそれぞれ別で、重ねない。

**ポート 9203 を別のアプリが使っている場合**: スクリプトは事前確認で中止し、使用中の相手を表示する(止めはしない)。

## 実行方法

### 一括で実行する(通常はこれ)

リポジトリのルートで、スクリプトを実行する。スタックの起動、起動の待機、pytest、後始末(`down -v` と `data/` の削除)までを行う。

```sh
scripts/run-api-integration-test.sh                  # 全件(306 テスト。うち 5 MiB 級・実測の 19 テストは既定で skip)
scripts/run-api-integration-test.sh --keep           # 終了後もスタックと data/ を残す(デバッグ用)
scripts/run-api-integration-test.sh -k test_30       # 1 ファイルだけ(ファイル名の語で絞る)
scripts/run-api-integration-test.sh -k "test_30 or test_40"   # 複数ファイル
scripts/run-api-integration-test.sh -k test_80       # Search API(SIT-80 以降)だけ
```

- `--keep` と `-h`/`--help` 以外の引数は、そのまま pytest に渡る。**絞り込みには `-k` を使う**。ファイルやノード ID(`ファイル::テスト名`)をパス引数で渡しても、既定のコマンドの末尾に `tests/integration/api` があるため絞られず、全テストが走る
- シナリオ ID(`AIT-nn`・`SIT-nn`)はテスト関数名に含まれない(ファイル冒頭の docstring にある)。`-k AIT-30` は **0 件になる**(終了コード 5)。ファイル名の語(`-k test_30`)かテスト名の語で選ぶ
- スクリプトは `docker compose -p loreley-it -f deploy/compose/compose.yaml -f tests/integration/api/compose.test.yaml up -d --build opensearch opensearch-init indexer crawler api web` で起動する。**`up --wait` は使わず**、3 秒間隔で状態を確認して、`opensearch`・`indexer`・`crawler`・`api`・`web` が healthy、`opensearch-init` が Exited(0) になるのを待つ(compose v2.3.3 では `--wait` が戻らないため)
- pytest の既定の引数は `-v -rP`(成功したテストの標準出力も表示する。障害系の観測値 `[observed]` がログに残る)
- 出力は標準出力と `tests/integration/api/results/pytest-YYYYMMDD-HHMMSS.log` に残る(`.gitignore` 済み)
- 異常終了したときは、`docker compose ps -a` と各サービスのログの末尾 100 行を表示してから、後始末する
- 障害系(AIT-90〜93。AIT-90〜92 は EP-15 と Search の 3 エンドポイントの停止中の応答も確認する)は、スクリプトが `LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` を渡したときだけ動く。pytest を直接実行したときは skip される(下の「障害系の安全策」)

#### 終了コード

| コード | 意味 |
| --- | --- |
| 0 | 全テスト成功 |
| 1 | pytest のテスト失敗、**または**引数・事前確認の失敗(Docker・uv が無い、ポート使用中、前回の `loreley-it` の残りなど)、**または**ロックを取れなかった(別の結合テストが実行中、残ったロック、`TMPDIR` にロックを作れない場合)。事前確認・ロックの失敗は標準エラー出力に理由が出るので区別できる |
| 2〜5 | pytest の終了コードのまま(2=中断。スタックに接続できない・メンテナンスフラグが残っている・`data/` がない、4=pytest の使い方の誤り、5=該当テストなし) |
| 10 | スタックの起動失敗(`up` の失敗、待機の上限超過、コンテナの異常終了) |
| 11 | テストは成功したが、後始末(`down -v`・`data/` の削除・ロックの解除)に失敗した。テスト失敗のときは、後始末に失敗しても pytest の終了コードのまま。後始末に失敗したら、標準エラー出力の手順で手動で消す |
| 130 / 143 | Ctrl-C(INT)/ TERM で中断(どちらも後始末まで行う) |

#### 環境変数

| 変数 | 既定 | 説明 |
| --- | --- | --- |
| `LORELEY_IT_WAIT_TIMEOUT_SECS` | `300` | 起動後の待機の上限(秒)。1 以上の整数 |
| `LORELEY_IT_SEARCH_HEAVY` | 未設定(skip) | `1` のとき、5 MiB 級の本文の機能テスト(`test_85_search_long_text.py`。13 テスト)を実行する。**スクリプトと CI は渡さない**(5 MiB 級の文書は Docker のメモリ(約 4 GB)を使い、時間もかかるため)。**ローカルの P6(Search API の結合テスト)では必ず有効にして実行する**。未設定のときだけ skip し、有効なのに安全条件・スタックの状態・容量などで実行できないときは skip ではなく失敗にする |
| `LORELEY_IT_SEARCH_MEASURE` | 未設定(skip) | `1` のとき、Search の負荷の実測(`test_86_search_measurements.py`。6 テスト。合否なし)を実行する。**スクリプトと CI は渡さない**。ローカルの P6 では必ず有効にして、全件実行とは**別の起動**(`--keep` のスタックに対して pytest を直接実行)で行う。負荷でスタックが不安定になりうるため、実測の後は `down -v` で作り直す |

この 2 つは、スクリプトが固定する値ではなく、**pytest の環境に付ける**(スクリプト経由なら、環境変数が pytest に継承される。例: `LORELEY_IT_SEARCH_HEAVY=1 caffeinate -i scripts/run-api-integration-test.sh`)。

`OPENSEARCH_VERSION`・`OPENSEARCH_HEAP_SIZE` などの compose の変数は、そのまま compose に渡る(`deploy/compose/.env.example`)。ただし次はスクリプトが固定し、上書きされない。

- ホスト側ポート 5 つ(`OPENSEARCH_HOST_PORT`・`INDEXER_HOST_PORT`・`CRAWLER_HOST_PORT`・`API_HOST_PORT`・`WEB_HOST_PORT`)と索引名 4 つ
- `LORELEY_CRON_TIMEZONE=Asia/Tokyo`: 既定(UTC)と違う値にして、共通変数が Crawler と api の両方に届くことを AIT-01(EP-14 の `cron_timezone`)で確かめる
- `LORELEY_IT_ALLOW_COMPOSE_CONTROL=1`: 障害系の許可
- `CRAWLER_DOCUMENTS_DIR`: `tests/integration/api/data` の絶対パス

要約(LLM)の `INDEXER_SUMMARY_ENABLED`・`INDEXER_LLM_*` もスクリプトが固定する(常に無効。API キーは渡さない)。`docker compose` を手動で実行する場合は `deploy/compose/.env` の値が使われるので、要約を有効にした `.env` があると文書が外部に送られる。

テストが読む環境変数(スクリプトが渡す。pytest を直接実行するときは自分で渡す): `LORELEY_IT_{OPENSEARCH,INDEXER,CRAWLER,API}_URL`(接続先。既定は `http://127.0.0.1:{9203,8000,8001,8080}`)、索引名 4 つ、`CRAWLER_DOCUMENTS_DIR`(未指定は `tests/integration/api/data`)、`LORELEY_IT_ALLOW_COMPOSE_CONTROL`。Search のシナリオ(SIT)が足した環境変数は、上の `LORELEY_IT_SEARCH_HEAVY`・`LORELEY_IT_SEARCH_MEASURE` だけ(合成文書の書き込みは `LORELEY_IT_OPENSEARCH_URL` の接続先を、下の安全条件で確認してから使う)。

### 手動で実行する(スタックを起動して pytest を直接実行する)

テストを繰り返し実行するときなど、スクリプトを使わずに起動と pytest を分ける手順。リポジトリのルートで実行する。

> **未確認**: この手順は、スクリプトと同じコマンドを書き出したもので、**通しの実行はしていない**。スクリプト経由の実行だけを確認した。

```sh
# 1. 検索対象のディレクトリを作る(Docker に作らせると root 所有になりうる(想定。未確認))
mkdir -p tests/integration/api/data && chmod 755 tests/integration/api/data

# 2. 起動(`--wait` は使わない。CRAWLER_DOCUMENTS_DIR は絶対パスで渡す。
#    AIT-01 が cron のタイムゾーンを確かめるので LORELEY_CRON_TIMEZONE も渡す)
CRAWLER_DOCUMENTS_DIR="$PWD/tests/integration/api/data" LORELEY_CRON_TIMEZONE=Asia/Tokyo \
  docker compose -p loreley-it -f deploy/compose/compose.yaml -f tests/integration/api/compose.test.yaml \
  up -d --build opensearch opensearch-init indexer crawler api web

# 3. opensearch・indexer・crawler・api・web が healthy になるまで待つ(opensearch-init は Exited (0) になる)。
#    crawler は起動時の回復が終わるまで接続できない(healthcheck の start_period は 180 秒)
docker compose -p loreley-it -f deploy/compose/compose.yaml -f tests/integration/api/compose.test.yaml ps

# 4. テストを実行する(障害系も動かすときだけ LORELEY_IT_ALLOW_COMPOSE_CONTROL=1 を付ける)
CRAWLER_DOCUMENTS_DIR="$PWD/tests/integration/api/data" LORELEY_IT_ALLOW_COMPOSE_CONTROL=1 \
  uv run --project tests/integration/api pytest tests/integration/api -v -rP

# 5. 後始末(ボリュームも消す。コンテナを消してから data/ を削除する)
docker compose -p loreley-it -f deploy/compose/compose.yaml -f tests/integration/api/compose.test.yaml down -v --remove-orphans
rm -rf tests/integration/api/data
```

- **`up` のときに `CRAWLER_DOCUMENTS_DIR` を渡さないと、compose の既定(`./documents`)が mount されるため、テストが `data/` に置いた文書を Crawler が読めず、失敗するはず**(想定。未確認)。`ps`・`down` では不要(想定。未確認)
- ノード ID で 1 テストだけ実行したいときは、この手順で pytest を直接実行する(例: `... pytest "tests/integration/api/test_20_crawl.py::<テスト名>"`)
- テストは `compose.test.yaml` の値(原本の上限 64 KiB、Crawler のポーリング間隔 10 秒、api の `127.0.0.1:8080` への publish など)を前提にしている。`deploy/compose/compose.yaml` だけで起動したスタックに向けて実行しない(本番用の `compose.yaml` は api を publish しない)
- スタックが起動していないと、pytest は接続できなかった理由と起動手順を表示して、終了コード 2 で中止する
- 手動の手順 5 は、手順 1〜4 を実行した場合の後始末。スクリプトの後始末と同じコマンド(スクリプトの読解による)

### 結合テスト同士は同時に実行できない(排他ロック)

Crawler の結合テスト(`scripts/run-crawler-integration-test.sh`)・Indexer の結合テスト(`scripts/run-indexer-integration-test.sh`)・MCP の結合テスト(`scripts/run-mcp-integration-test.sh`)とは、**プロジェクト名(`loreley-it`)と OpenSearch のポート(9203)が同じ**ため、同時には実行できない。4 本のスクリプトは**排他ロック**で同時実行を拒否する。どれかを終えてから、別の 1 本を実行する。

- 後から起動した側は、**何も消さずに終了コード 1 で中止**し、ロックの保持者の PID・開始時刻・スクリプト名を表示する
- ロックは `${TMPDIR:-/tmp}/loreley-it.lock`(ディレクトリ)。リポジトリの外に置くため、別の clone・worktree で起動した実行とも排他される。事前確認の直前に取り、通常終了・INT・TERM・`--keep` のときも終了時に解除する(`--help` と引数エラーでは作らない)。`--keep` で残したスタックはロックでは守られず、次の実行は事前確認(コンテナの残り)で中止する
- **SIGKILL・電源断などで残ったロックは、自動では解除されない**。次の実行が終了コード 1 で中止し、保持者の PID と解除の手順を表示するので、`ps -p <PID>` で保持者が動いていないことを確かめてから、表示される手順(`rm -rf '<ロックのパス>'`)で手動で解除する
- **実行中のロックを誤って手動で解除すると、排他が破れる**。別の実行がロックを取り直したあとに先発が終わると、先発は保持者の PID が自分と違うため、そのロックを消さずに警告を出すだけで終わる
- 排他されないもの: `TMPDIR` が実行ごとに異なる環境(macOS の別ユーザーなど)から起動した実行、pytest や `docker compose` を手で直接実行した場合

## 結果の見方

- 失敗したテストの詳細は、`results/` のログの `FAILURES` の節にある。スタックの状態は、同じ実行の最後に出る `docker compose ps -a` と各サービスのログの末尾(異常終了のとき)を見る。`--keep` で残したスタックなら、`docker compose -p loreley-it -f deploy/compose/compose.yaml -f tests/integration/api/compose.test.yaml logs api`(`crawler`・`indexer` も同様)で全体を見られる
- `wait_for_idle`(各テストの前後のジョブの待ち)は、通常は 503 を許さず失敗にする。`LORELEY_IT_SEARCH_HEAVY=1` か `LORELEY_IT_SEARCH_MEASURE=1` のときだけ、5 MiB 級の文書を読んだ後の 429 由来の 503 を回復待ちとして許し、時間切れのメッセージに観測した 503 の回数(`unavailable_count`)を含める
- Search の結果の記録は [docs/v0.x/test-results/search-api-integration.md](../../../docs/v0.x/test-results/search-api-integration.md)(5 MiB 級の機能テスト・実測の `[observed]`、429 の裏付けの結果を含む)
- `--keep` で残したスタックに対して pytest を繰り返すと、テストが作るソース(`it-` で始まる。削除しない。Search のシナリオも 1 回の実行で 4 つ足す(SIT-92 の 2 つと SIT-93・SIT-97 の 1 つずつ)。合成文書は削除される)が積み上がる。`support.py` の `OpenSearchProbe` は、ソースの全件を 1 回の検索(上限 100 件)で読み、上限に達するとアサートで失敗する(AIT-30 の全行照合など)。**100 件に達する前に、`down -v` でスタックごと作り直す**
- 窓を見逃したときのテスト(AIT-20・23・50・60)は、見逃したことが分かるメッセージで失敗する。待ちが上限を超えたときは、最後に観測した状態が付く
- 障害系は、設計が複数の値を許す箇所の実測値を `[observed]` 付きで出力する(`-rP` でログに残る)
- 実行結果の記録は [docs/v0.x/test-results/admin-api-integration.md](../../../docs/v0.x/test-results/admin-api-integration.md)

## シナリオ一覧

各テストの docstring に、【何を確認するか】【前提と手順】【期待する結果とその根拠(設計書の章)】【単体テストでは確認できず実機で確認する点】がある。EP は `admin-api-v0.1.md` の通し番号(EP-01〜14)と、`admin-api-v0.3.md` で追加した EP-15。Admin API のシナリオ(AIT)は全部で 43 テスト(AIT-11 のパラメータ 2 件、AIT-76 のパラメータ 5 件、AIT-61・AIT-93 を含む)。EP-01〜15 のすべてを、少なくとも 1 つのシナリオが実コンポーネント経由で呼ぶ。Search API のシナリオ(SIT。下の表)は 62 テスト(`test_80_search.py` の 17 テストと、`test_81_search_japanese.py` の 45 テスト)。合計 105 テスト。スタックに接続しない基盤の確認(`test_05_guards.py`。85 テスト。下の「基盤の確認」)があり、通常の全件は 190 テスト。このほかに、**環境変数で有効にしたときだけ動く** 5 MiB 級の機能テスト(13 テスト。`test_85_search_long_text.py`)と実測(6 テスト。`test_86_search_measurements.py`)がある(「5 MiB 級の機能テストと実測」)。

| ID | ファイル | EP | 何を確認するか |
| --- | --- | --- | --- |
| AIT-01 | `test_01_startup.py`(5 テスト) | `/healthz`・13・14・12 | `/healthz` が 200。EP-13 が 8 件を固定順で返し、crawler・indexer・opensearch・api・web が `normal`、他 3 つが `not_configured`。EP-14 が `cron_timezone=Asia/Tokyo`・`dashboards_url=null`(共通変数が届いている)。EP-12 に 4 索引(`loreley-documents-000001`・`loreley-deletions`・`loreley-jobs`・`loreley-sources`)が含まれる。`/api/admin/v1/openapi.json` は 404(`OPENAPI_ENABLED` は既定の無効) |
| AIT-10 | `test_10_sources.py` | 3・4・1・2 | 登録 201(`loreley-sources` に `ttl`(秒)・`ratio_threshold`(割合)へ変換して保存)、同内容の再送 200、内容違いは 409 `source_already_exists`、EP-02 の初期状態、更新、EP-01 の昇順 |
| AIT-10 | `test_10_sources.py`(2 テスト) | 3・4・2・1 | 説明(`description`): 前後の空白を除いて(空・空白だけ・省略・`null` は null)保存され、EP-03・04・02 に同じ値で現れる。空白だけが違う再送は 200、別の説明は 409。EP-01 の行に出ない。1,001 コードポイントは 400 `invalid_request`(`description`・`range`)で保存されず、1,000 は通る |
| AIT-11 | `test_10_sources.py`(3 テスト) | 3・4 | 実 Connector の違反(相対 `root`・未知項目)が 400 `config_invalid`。`field`・`reason`・`detail`・`crawler_message` が付き、保存されない(EP-03・04) |
| AIT-12 | `test_10_sources.py` | 2・4・5・6・8・11 | 未登録ソースへの操作: EP-04・05・06 は 404 `source_config_not_found`、EP-02・11 は 404、EP-08 は 200 `released=false` |
| AIT-20 | `test_20_crawl.py` | 6・10・2・9・5・8・1 | クロール起動(202)→ `running` を観測。実行中: EP-02 `held_crawl`、EP-06 再送・EP-05 は 409 `lock_held`、EP-08 は 409 `lock_in_use`(ID 指定で読むロックと 409 を先に確認し、検索で読む EP-02 の最終クロールと EP-09 の実行中ジョブは反映を待って後に確認)。終了後: EP-10 `succeeded`・登録件数・削除結果、EP-02・01 の更新。実行中の 409 で再送した `force_delete=true` が走行中のジョブに適用されていないこと(EP-10 の `force_delete`・`rewrite_mode` が `false`)。OpenSearch のジョブ記録と突き合わせる |
| AIT-21 | `test_20_crawl.py` | 6・10・1 | `force_delete=true`・`rewrite_mode=true` の中継。クロール A(4 件)→ 2 件削除 → 通常のクロール B は割合ルールで削除が止まる → `force_delete=true` のクロール C で削除される。TTL は実時間で待つ(約 55 秒) |
| AIT-22 | `test_20_crawl.py` | 6・10 | 中断した実行の状態がないソースで `resume_if_available=true`(クロール前と、完了したクロールの後の 2 回)。202 と EP-10 の `resume_if_available=true`、EP-10 の `resume` が `mode=new`・`new_run_reason=no_saved_state`。強制終了からの再開は Crawler の結合テスト(CIT-90・91)が確かめる |
| AIT-23 | `test_20_crawl.py` | 6・7・10 | md 400 件のクロールを、登録が 100 件以上になったら取り消し(202 → `cancelled`)、`resume_if_available=true` で起動する。EP-10 の `resume` が `mode=resumed`・`resumed_from_job_id` は取り消したジョブ・`attempt=2`・引き継ぎの件数(登録済み 100 件以上、残りは未処理の文書、未処理の探索対象 0)で、索引は 400 件になる |
| AIT-30 | `test_30_queries.py` | 1 | EP-01 の全行の `last_crawl`・`last_completed_at`・`document_count` を、OpenSearch 直読みの独立計算と照合(2 回・1 回・0 回クロールした 3 ソースと、`loreley-jobs` に `crawl` のジョブ記録と文書を持つ登録済みソースが 11 件以上になるまで md 1 件のソースを実際にクロールして補った状態の全ソース。`terms` 集計の既定 `size`(10)を超える数のジョブ・文書を持つ行が返ることを、独立計算側と api の応答側の両方で確認する。登録だけでクロールしないソースは `terms` のバケットを作らず検出力がないので、補いに使わない)。`source_id` 昇順 |
| AIT-31 | `test_30_queries.py` | 9・10 | `source_id`・`status` の絞り込みと `total`、`sort=queued_at`/`-queued_at` の順序逆転、範囲外ページは `items=[]`、`window_limit=10000`、`latest_for_source` |
| AIT-32 | `test_30_queries.py` | 12 | EP-12 の `indices`・`shards`・`nodes`・`cluster` を `_cat/*`・`_cluster/health` の直読みと照合 |
| AIT-40 | `test_40_documents.py` | 11・10・1 | 通常の md・壊れた PDF 26・上限超過 2 を 1 回クロール。`tab_counts`・`document_count`、`extract_failed` のページング(25 件 + 1 件、重複なし)、既定・昇順の並びと同順位の `document_id` 昇順、`oversize` の項目(各行の `external_id` を独立実装でハッシュした値が `document_id` と一致することを含む)、EP-10 の件数 |
| AIT-41 | `test_40_documents.py` | 11 | スキップ記録 2 件(OpenSearch へ直接書き込み)の `existence`(`existing`・`new`)が `ids` クエリで決まる。`tab_counts.skipped` |
| AIT-50 | `test_50_cancel_and_lock.py` | 6・7・9・10・2 | 実行待ちのジョブは 200 で取消。実行中のジョブ(終了通知の送信開始後)は 202 で受け付けられ `cancelled`、`cancel_after_finish_notice`・警告 `polling_aborted` が付く。終端のジョブの再取消は 409 `job_already_finished` |
| AIT-51 | `test_50_cancel_and_lock.py` | 2・6・8 | 孤児ロック(OpenSearch へ直接書き込み)が EP-02 で `orphan`、EP-06 は 409 `lock_held`、EP-08 で解放(`released=true`・`failed_job_id=null`)、再送は `released=false`、解放後のクロールが成功する |
| AIT-60 | `test_60_source_deletion.py` | 5・7・6・1・2・10・11・8 | 別ソースのクロール実行中にソース削除(EP-05)を起動: 実行待ちの間は EP-02 `held_delete`、EP-06 は 409 `lock_held`、削除ジョブの取消は 409 `job_not_cancellable`、EP-08 は 409 `lock_in_use`。完了後に対象ソースの文書・記録・設定が消え、別ソースは残る。対象ソースの過去のクロールのジョブと削除ジョブは、削除後も EP-10 で読め `loreley-jobs` に残る(スキップ記録の削除は、スキップ記録を作れないため未検証) |
| AIT-61 | `test_60_source_deletion.py` | 5・3・2・10 | 削除の完了後に同じ `source_id` で登録し直し(EP-03。201)、古い削除ジョブの ID を `rerun_of` に付けた EP-05 は 409 `delete_rerun_not_allowed`(`details` なし)で拒否される。再登録したソースは EP-02 で `active`・ロックなし、`loreley-sources` に `active` で残り、`source_delete` のジョブ記録は最初の 1 件のまま(Crawler に送られない) |
| AIT-70 | `test_70_opensearch_request.py` | 15 | `GET /`・`GET /_cluster/health` が `status=200`・JSON の `body`・`truncated=false` で返る(OpenSearch への読み取りの中継。EP-15 自体は 200) |
| AIT-71 | `test_70_opensearch_request.py` | 15 | `HEAD` は、存在する索引が `status=200`・存在しない索引が `status=404` で、どちらも `body` が空(EP-15 は 200)。HEAD の後の GET も壊れない |
| AIT-72 | `test_70_opensearch_request.py` | 15 | `GET /_cat/indices?v` が `text/plain` で、`body` は JSON でない(`?v` の見出し行つき)。存在しないパスの 404・不正な検索本文の 400 が、503 にならず `status` に入る |
| AIT-73 | `test_70_opensearch_request.py` | 15 | 本文つきの `GET /loreley-sources/_search`(`size=0`・`terms` 集計)の `aggregations`・`hits.total` が、OpenSearch を直接読んだ結果と一致する(本文が検索として実行される) |
| AIT-74 | `test_70_opensearch_request.py` | 15 | NDJSON の本文を `Content-Type: application/json` のまま `GET /_msearch` で送ると OpenSearch が受け付ける(`responses` が 2 件)。末尾の改行がないと OpenSearch が 400(AAPI-U-13 の実機確認) |
| AIT-75 | `test_70_opensearch_request.py` | 15 | `POST`・`PUT`・`DELETE`・小文字 `get` は 400 `invalid_request`(`method`・`unsupported`)で、OpenSearch に届かない(POST・PUT の索引が作られず、DELETE の対象の索引が残る) |
| AIT-76 | `test_70_opensearch_request.py`(5 テスト) | 15 | `//host`・`@host`・制御文字(改行・DEL)のパスが 400(`path`・`format`)、HEAD に本文は 400(`body`・`exclusive`) |
| AIT-77 | `test_70_opensearch_request.py` | 15 | 応答が 1 MiB を超えると `truncated=true`・`body` が 1,048,576 バイトで切れ、JSON として閉じない(超過は `GET /_analyze` の `explain` で作る) |
| AIT-78 | `test_70_opensearch_request.py` | 15 | 副作用のある GET(`/_flush`・`/_refresh`・`/{索引}/_refresh`・`?scroll=1m`)が拒否されず実行される(flush の累計回数が増える。AAPI-U-14・P1)。`/_nodes`・`/_cluster/settings`・`/_snapshot` が読める |
| AIT-79 | `test_70_opensearch_request.py` | 15 | 日本語の本文(`GET /_analyze`、`standard`)を送り、応答の `tokens[].token` を連結すると元の文字列に戻る(UTF-8 の往復) |
| AIT-90 | `test_90_component_failures.py` | 全 | Crawler 停止: EP-13 の `crawler` が `abnormal`。EP-03〜08 は 503 `crawler_unreachable`、他の EP(EP-15 を含む)は 200。復旧後にクロールが成功する。**Search の 3 エンドポイントも停止中に正常に応答する**(SEP-01 は合成文書 1 件で 200、SEP-02 は 200 で本文、SEP-03 は 200) |
| AIT-91 | `test_90_component_failures.py` | 全 | Indexer 停止: EP-13 の `indexer` が `abnormal`、読み取りの EP(EP-15 を含む)は 200。停止中に始めたクロールとソース削除は Crawler 側で `failed`・`failure_reason=indexer_unavailable`(`failure_detail` は「Indexer が応答しない」を含む)になる(部分失敗)。クロールのロックは解放され EP-02 の `last_crawl` がそのジョブになる。削除は `deleting` の状態の見え方を確認する。復旧後、失敗した削除ジョブと違う ID を `rerun_of` に付けた EP-05 は 409 `delete_rerun_not_allowed` で Crawler に送られず(`deleting` のまま、ロックなし、削除ジョブの記録は 1 件)、失敗した削除ジョブの ID を付けた再実行(EP-05。202)とクロールの再実行(EP-06)で完了する。**Indexer の停止中も Search の 3 エンドポイントが正常に応答する**(AIT-90 と同じ) |
| AIT-92 | `test_90_component_failures.py` | 全 | OpenSearch 停止: 読み取りの EP と EP-15 は 503 `unavailable`(EP-15 の `message` は固定文で、送ったパスを載せない)、EP-13 の `opensearch` が `abnormal`、EP-14 と `/healthz` は 200、EP-06 は 503。復旧後に 4 サービスが healthy になり、読み取り・EP-15 とクロールが戻る。**Search の 3 エンドポイントも停止中は 503 `unavailable`・`retryable=true`、復旧後は正常に応答する**(合成文書は再起動後も残る) |
| AIT-93 | `test_90_component_failures.py` | 全 | web 停止: EP-13 の `web` だけが `abnormal`(`reason` は `connection_refused` か `name_not_resolved`。実測値を `[observed]` で記録)、他は `normal`。EP-01・09・12・14 と `/healthz` は 200。復旧後に EP-13 の 5 つが `normal` に戻る |

### Search API のシナリオ(SIT。`test_80_search.py`・`test_81_search_japanese.py`)

SEP-01 は `GET /api/search/v1/documents`、SEP-02 は `GET /api/search/v1/documents/{document_id}`、SEP-03 は `GET /api/search/v1/sources`(設計は `docs/v0.x/system-design/api/search/`)。合成文書(`SyntheticDocumentWriter`。「合成文書の安全条件」)を使うシナリオは、テストごとに `it-search-` で始まる専用の `source_id` を作る。期待値は検索結果から導かず、文書を作ったテストの側(`document_id` の独立実装・書いた日付)と OpenSearch の直読みで決める。

| ID | 対象 | 何を確認するか |
| --- | --- | --- |
| SIT-80 | SEP-01 | AND(`alpha beta` は両方を含む文書だけ)、大文字小文字を区別しない、部分一致(`alpha` → `alphabet`)は単語として一致する文書より下位、`*`・`OR`・`field:value` が演算子にならない(`alpha*` は `alphabet` に当たらない)、記号のみの `q`(`---`・`*`・`!!!`)は、その並びを含む文書がなければ全件でなく 200・0 件 |
| SIT-81 | SEP-01 | `経理 手順`(`経理` がタイトルだけ、`手順` が要約だけ)が `cross_fields` + AND で 1 件に当たる。`経理`・`手順` の単独の当たり |
| SIT-82 | SEP-01 | `東京都` は `京都` の文書(`東` が別の位置にあっても)に当たらない。`東京` と `都` が離れた文書には当たり、`東京都` が連続する文書がフレーズ加点で上位(`score` が大きい)。`京都` は `東京都` の文書にも当たる |
| SIT-83 | SEP-01 | キーワードなしの並びが `source_updated_at` 降順 → 同日時は `document_id` 昇順 → 日付なしは末尾(その中も `document_id` 昇順)。`score` は `null`、ページをまたいでも重複・取りこぼしがない |
| SIT-84 | SEP-01 | `source_ids` の絞り込み(複数は OR・繰り返しの形)、存在しない ID は 200・0 件、`offset` が `total` 以上は 200・`items=[]` |
| SIT-85 | SEP-01 | 合成文書 10,001 件(Bulk)で `total` が 10,001(キーワードあり・なし)、`offset + limit` = 10,000 は 200(末尾の位置の文書が計算どおり)、10,001 は 400 `invalid_request`(`offset`・`range`)。Bulk・検索・削除の所要時間を `[observed]` |
| SIT-86 | SEP-01 | `digest` が強調の印・要求の目印のないプレーンな本文の断片(`<script>`・`&amp;` が元のまま。本文自体の U+E000・U+E001 は残る。4 バイトの絵文字が割れない)、当たりが本文にないときは本文の先頭、`extract_failed` は `[]`(`summary` も `null`)、キーワードなしでも本文の先頭 |
| SIT-87 | SEP-01 | 句読点・語区切りのない長い連続(漢字・ひらがな・カタカナ・空白なし ASCII・16 進・数字・全角英数・4 バイトの漢字。各 3,000 コードポイント)で、`digest` の各断片が 300 コードポイント以下で本文の部分文字列、キーワードあり(先頭・中央・末尾に置いた、本文のほかの位置に現れない 2〜4 字の目印を `q` にする)は目印が断片に入る(当たり位置を保つ)、キーワードなしは本文の先頭 300、本文自体の U+E000・U+E001 が残り、応答が壊れない。断片の長さを `[observed]` |
| SIT-88 | OpenSearch 直接 | SAA-U-7: `_source.includes` と `highlight` の併用を、`excludes` と並べて `[observed]`(assertion は 200・1 件だけ) |
| SIT-89 | SEP-02 | 全文・範囲(`offset`・`max_length`)・`next_offset` でのページ連結が、絵文字・結合文字を含む本文でコードポイント単位。150,000 コードポイントの本文を `max_length=100000` で 2 回に分けて取得、`max_length=100001` は 400 |
| SIT-90 | SEP-02 | `offset` が本文の長さ以上(int64 の最大を含む)は 200・`content=""`、int64 超は 400。空の本文、`extract_failed`(`content`・`total_length` が `null`)、`truncated=true` は範囲外の `offset` でも索引の値のまま |
| SIT-91 | SEP-02 | 存在しない・削除済みの `document_id` は 404 `document_not_found`、大文字・63 桁・65 桁・16 進以外は 400 `invalid_request`(`document_id`・`format`) |
| SIT-92 | SEP-03・EP-01 | SEP-03 の全行(`document_count`・`last_crawl`・`last_completed_at`・`connector_type`・`description`・`status`)が OpenSearch の直読みから独立に計算した値と一致し、Admin の EP-01 の共通の項目とも一致する。`extract_failed` を含む全文書を数える。行は `source_id` の昇順 |
| SIT-93 | SEP-01・02(実パイプライン) | スモーク 1 本: 実 Crawler・実 Indexer で索引した文書を検索・取得できる。NFD のファイル名が `title`・`path`・`external_id` とも NFC で索引され、NFC の `q` も NFD の `q` も当たる(SAPI-U-13・SAA-U-3)。`document_id` が独立実装と一致 |
| SIT-94 | SEP-01 | 最大長(NFC 後 100 コードポイント)の `q`(異なる漢字 100 字・`㍿` 100 個・結合文字つきの漢字 50 組・空白区切りの 1 文字の語 50 個・絵文字 100 個)が 200 で、それを本文に含む文書が当たる。既知の制限の `ﷺ` 100 個は、含む文書があるとき 503 `unavailable`。101 コードポイントは 400(`q`・`range`)。所要時間を `[observed]` |
| SIT-95 | SEP-01 | SAA-U-8: api に直接送った長い URL(`source_ids` 50 件 × 256 文字、未知のパラメータ名を 8・20・60 KiB)の挙動を `[observed]`(assertion は HTTP の応答があり 500 でない) |
| SIT-97 | SEP-01・02(実パイプライン) | 実 Crawler・実 Indexer で索引した docx の日本語の本文が検索に当たり、取得した本文が段落は行・表のセルはタブ区切りになる(indexer-architecture-v0.14 4.5) |

### 認証と guest のシナリオ(AIT。ファイル名の番号と同じ)

| ID | ファイル | 確かめること |
| --- | --- | --- |
| AIT-02 | `test_02_initial_admin.py` | 初期管理者と、初回のパスワード変更 |
| AIT-03 | `test_03_guest_setup.py` | ローカル構成の新規セットアップで guest が有効になること、再起動で設定を上書きしないこと、前の版の索引にマッピングが足されて無効の guest ができること |
| AIT-75 | `test_75_auth.py` | ログイン・セッション・API トークン |
| AIT-76 | `test_76_search_authorization.py` | 利用者と guest の閲覧範囲が検索に効くこと |
| AIT-77 | `test_77_guest.py` | 資格情報の「なし」と「不正」、guest ができないこと、代理トークンが検索にだけ使えて元のセッションの失効に従うこと、その発行口に `web` から届かないこと |
| AIT-78 | `test_78_network_isolation.py` | `web` から `indexer`・`crawler` に届かないこと(対照として、`api` からは届くこと) |
| AIT-88 | `test_88_web_auth.py` | `web` の View の認証(guest の有効・無効) |
| AIT-89 | `test_89_public_config.py` | 公開構成への切り替えと、guest の公開の許可 |
| AIT-95 | `test_95_auth_indices.py` | 認証の索引がないときの扱い |

### 日本語の全文検索のシナリオ(SIT-120〜128。`test_81_search_japanese.py`)

確認ケースの正本は `search-api-architecture-v0.3.md` 13.3。文書は `test_80_search.py` と同じく合成文書を書く。

| ID | 対象 | 何を確認するか |
| --- | --- | --- |
| SIT-120 | SEP-01 | 確認ケース(C1〜C16・C18〜C21)を 1 つずつ: 単語の一致(`東京都` は「京都の観光」に当たらない)、部分一致、1 文字の語・記号の違い、活用形、全角半角・大小文字、日英混在、0 語。設計が挙動を定めていない入力は `[observed]` |
| SIT-121 | SEP-01 | 語がタイトルと本文に分かれた文書が当たる(フィールドをまたぐ AND)。NFD のタイトルに NFC の `q` が当たる |
| SIT-122 | SEP-01・OpenSearch 直接 | 条件をそろえた文書が、kuromoji のフレーズ > kuromoji の AND > 2-gram のフレーズの順に並ぶ(短文・型番・長文の 3 組) |
| SIT-123 | SEP-01 | 2-gram だけで当たった文書の `digest` が、本文の後ろのほうの当たりを含む。タイトルだけで当たった文書は本文の先頭 |
| SIT-124 | SEP-01 | 半角カナ・全角英数・`㍿` を含む本文の `digest` が、原文の表記のまま当たりを含む |
| SIT-125 | OpenSearch 直接 | 索引のアナライザ(`_analyze`)が、設計書(Schema v0.12 4.1)のとおりの語・gram を作る。`analysis-kuromoji`・`analysis-icu` が本体と同じ版で入っている(JA-4) |
| SIT-126 | SEP-01・OpenSearch 直接 | 複合語を含むフレーズ(`は関西国際空港を利用`)が kuromoji のフレーズで当たる |
| SIT-127 | SEP-01・OpenSearch 直接 | 改行で分かれた語は語の AND で当たり、2-gram のフレーズ(空白・改行まで区別する)では当たらない |
| SIT-128 | SEP-01・OpenSearch 直接 | kuromoji のフレーズ(段 1)だけの差(2 文書とも kuromoji の AND に当たり、2-gram のフレーズには当たらない)で、順位とスコアが決まる |

### 基盤の確認(`test_05_guards.py`。85 テスト。スタックに接続しない)

SIT・AIT のシナリオではない。`docker` と OpenSearch への HTTP(`httpx` のトランスポートを記録用の偽物に差し替える)を差し替えて、テスト基盤の安全装置を確かめる。実際のネットワークには接続しない。スタックが起動していなくても動く(このファイルだけ `conftest.py` の自動のフィクスチャを何もしないものに差し替えている。`-k test_05` で単独に実行できる)。

- `verify_loreley_it_opensearch`(合成文書の書き込み先の確認。「合成文書の安全条件」の 1)の許可 1 件と拒否: URL(`localhost`・`::1`・10.0.0.5・ドメイン名・https・ポートなし・http 以外。docker も HTTP も呼ばずに拒否)、docker を実行できない・失敗する、コンテナが 0 個・2 個、プロジェクトまたはサービスのラベルが違う、接続先ポートの publish がない(別ポート・別の `HostIp`・publish なし)、ノード名とコンテナのホスト名の不一致、エイリアスが 2 つの索引を指す
- `docker ps` の絞り込み: `label=com.docker.compose.project=loreley-it`・`label=com.docker.compose.service=opensearch`・`status=running` の 3 つの `--filter` を渡すこと。拒否のメッセージが、実際の値(publish の一覧、ノード名とコンテナのホスト名の両方)を含むこと(CI で安全条件が通らないときの原因の切り分け用)
- `SyntheticDocumentWriter`(「合成文書の安全条件」の 2〜6)の**書き込み・削除側**: `delete_source` が `{"query": {"term": {"source_id": <id>}}}` と完全一致する本文を `/loreley-documents/_delete_by_query`(`refresh=true`)へ送ること、`it-search-` で始まらない ID・この書き込み口で作っていない ID・所有の集合に入れた接頭辞のない ID は `write`・`delete_source`・`count` のどれも `SyntheticWriteRefusedError` で拒否され HTTP を 1 回も送らないこと、`_delete_by_query` が 200 でも残存件数が 1 以上なら失敗すること、削除の失敗(200 以外・`failures`)、テスト本体が失敗しても `owned_source` が削除すること、Bulk の各アクション行が `{"create": {"_id": ...}}` だけで `_index` を含まず `/loreley-documents/_bulk` へ送ること、`SYNTHETIC_SOURCE_ID_PREFIX` が `it-search-` であること。`cleanup_all` は 1 件の削除に失敗しても残りの `source_id` を消し、最後にまとめて送出すること(クライアントは必ず閉じる)
- `make_long_text`(5 MiB 級の合成本文): 小さいサイズで、当たりの語が各 1 回・位置が先頭 < 中央 < 末尾、同じ seed で同じ本文、種類ごとの文字種(日本語の文章は漢字・ひらがな・U+3095・U+3096 を含まない、英語の文章は ASCII のみ、漢字の連続は漢字のみ)
- `count_read_failures`(429 由来の 503 の裏付けに使う api のログの数え方。上の「429 由来の 503 の区別」): `status=429`・`kind=timeout` の分け方、`other` に数える行(`status=503`・応答の形の異常・400 の拒否・`mget` の失敗・読めない値のある文書・ソース)、`OTHER_UNAVAILABLE_LOG_MARKERS` の文言がすべて試料の行に当たること
- 実機のログに対する集計の確認は、`test_85_*`・`test_86_*` の実行(ログの実際の文言との一致)が担う

### 5 MiB 級の機能テストと実測(`test_85_*`・`test_86_*`。環境変数で有効にしたときだけ動く)

通常の実行(スクリプト・CI)では skip する。ローカルで Search API の結合テストを確認するとき(P6)は、必ず有効にして実行する(`LORELEY_IT_SEARCH_HEAVY=1` は全件実行に付ける。`LORELEY_IT_SEARCH_MEASURE=1` は別の起動で付ける)。**環境変数が未設定のときだけ skip する**。有効なのに、合成文書の安全条件(「合成文書の安全条件」)・スタックの状態・容量などで実行できないときは、skip ではなく失敗にする(必須の機能テストを skip のまま完了にしない)。

| ID | ファイル | 何を確認するか |
| --- | --- | --- |
| SIT-100 | `test_85_search_long_text.py`(9 テスト) | 約 5 MiB の本文 3 件(日本語の文章・英語の文章・漢字だけの連続。各本文は先頭・中央・末尾に、その本文だけの当たりの語を持つ。漢字だけの連続の語は漢字 2 文字)の、先頭・中央・末尾の語をキーワード検索(ハイライトあり)で見つけられる(種類 3 × 位置 3)。200 で `total`=1・項目は 10 個、`digest` が強調の印のない本文の断片(本文の部分文字列)で、300 コードポイント以下、当たりの語を含む。断片の長さ・応答サイズは `[observed]` |
| SIT-101 | `test_85_search_long_text.py` | キーワードなし(`source_ids` だけ)の検索(ハイライトあり)が、5 MiB 級の 3 件に成功し、`digest` の先頭の断片が本文の先頭(各断片は 300 コードポイント以下。漢字だけの連続は本文の先頭 300) |
| SIT-102 | `test_85_search_long_text.py`(3 テスト) | 取得(SEP-02)の既定・範囲・ページ送り(`max_length=100000`)・末尾が、コードポイント単位で欠けず、全ページを連結すると投入した本文と一致する。`total_length`・`next_offset`・`truncated` が S のとおり |
| SIT-110 | `test_86_search_measurements.py` | 実測: Search 負荷なしの Admin(EP-01)・`/healthz`・Search の基準の応答時間 |
| SIT-111 | `test_86_search_measurements.py` | 実測: Search 同時実行 4・8・16 の Search の応答時間・429(503)と、その最中の Admin(EP-01)・`/healthz` の応答時間 |
| SIT-112 | `test_86_search_measurements.py` | 実測: Search 16 + Admin 同時実行(4・8・16)。Admin の応答時間・失敗と、OpenSearch への接続の作り直し(`total_opened`) |
| SIT-113 | `test_86_search_measurements.py` | 実測: 5 MiB 級の文書の並列の取得・検索(ハイライトあり)での api・OpenSearch の CPU・メモリ(`docker stats`)と `/healthz` の応答時間 |
| SIT-114 | `test_86_search_measurements.py`(最悪ケースと段階的な増量) | 実測: 最悪ケース(5 MiB 級・キーワードなし・ハイライトあり・`limit=100`)の単独(要求の間を 0.5 秒空ける。基準)・単独の背中合わせ・同時実行 4・8・16。所要時間・429・読み取りのタイムアウト・応答サイズ・CPU・メモリ。`limit=100` の全件が 5 MiB 級の値は、投入できた件数からの**推定**(`ESTIMATE` と明記) |
| SIT-115 | `test_86_search_measurements.py` | 実測: 区切りのない漢字だけの 5 MiB 級の本文 4 件(OpenSearch の断片が本文全体になる最悪の形。API が `digest` を 300 コードポイントに切る)の、キーワードなし・`limit=100` の単独(間を 0.5 秒空ける)と同時実行 4。応答サイズ・所要時間・CPU・メモリ。`digest` の断片の長さと応答の大きさを 1 回 `[observed]` に記録 |

- **機能テスト(SIT-100〜102)**は、合否がある。合格は、200 で応答の形・内容が正しいこと(取得した本文が投入した本文と一致、切り出しの範囲・`next_offset`・`total_length` が S のとおり、`digest` の断片が本文の部分文字列で 300 コードポイント以下)。許容する例外は、**429 由来と裏付けられた 503 `unavailable`・`retryable=true` だけ**(下の「429 由来の 503 の区別」)。裏付けられない 503・500・応答の破損・不正な JSON は失敗。許容した 503 は、5 秒待って送り直す(6 回まで。続くなら検証できないので失敗)。
- **実測(SIT-110〜115)**は、**値に対する assertion を置かない**。確認するのは、Search・Admin・`/healthz` の応答が 200 か、429 由来と裏付けられた 503 であることだけ。値は条件(並列度・時間・件数・文書のサイズ)と一緒に `[observed]` で出力する(`-rP`)。応答時間はホストの Python のスレッドから見た値(スレッド・GIL の影響を含む)。負荷は、同じ api へ一定時間(10 秒。長い文書は 20 秒)背中合わせに送り(「単独の基準」は、512 MB のヒープの 429 を避けるため、要求の間を 0.5 秒空ける)、Admin・`/healthz` は別のスレッドが 0.2 秒おきに測る。`docker stats --no-stream` は 1 回が 1〜2 秒かかるので、間を空けずに繰り返す(間隔の中央値を記録する)。失敗(終了コード非 0・タイムアウト・解釈できない出力)は 1 秒待って続け、回数を `failed_attempts` に記録する(サンプルが 0 件のときの切り分けに使う)。
- 5 MiB 級の文書は、1 MiB × 4 件から、5 MiB × 4・10・20 件へ**段階的に増やす**(SIT-114 の `stage`)。段階ごとに最悪ケースの単独実行を測り、200 以外(429 由来の 503 を含む)・再起動・OOM・応答時間が 30 秒超になったら「不安定」とし、その段階を捨てて直前の段階で残りを測る(`[observed]` の `unstable_reasons` に理由を出す)。**1 段目が不安定なときは、直前の段階がないので、その段階を使う**(値への assertion は置かない)。段階を止めてよいのは「不安定」の判定のときだけで、裏付けのない 503・500・接続断・文書の書き込みの失敗・書き込みの安全条件の拒否は、段階を止めずにテストを失敗にする。**HTTP 層の失敗(クライアントのタイムアウト・接続エラー。`status=0`)も、「不安定」ではなく失敗のまま**にする(意図した扱い。応答が返らない失敗は 429 由来と裏付けられず、過負荷なのかスタックの異常なのかを区別できない。「不安定」として吸収すると失敗が隠れる)。`limit=100` の全件(100 件 = 約 500 MiB)は Docker のメモリ(約 4 GB)では投入できない。
- 文書の本文は決まった種(seed)から作る(同じ条件なら同じ本文)。日本語の乱数の本文は、ひらがなから U+3095・U+3096(ゕ・ゖ)を除く(実機の unified ハイライタがこの 2 文字を区切りとして扱い、「句読点のない連続」でも断片が切れてしまうため)。

#### 429 由来の 503 の区別(0004 S1)

応答が 503 `unavailable`・`retryable=true` というだけでは、429 由来と判定しない。次の 2 つで裏付ける(`support.py` の `ApiLogReader`・`RejectionObserver`)。

- **最終的な失敗**(api が再試行を尽くして 503 を返した件数): api のログ(`docker compose -p loreley-it ... logs api`。読み取りだけ)の行を、次のとおりに数える(`support.py` の `count_read_failures`)。ログの件数は、スナップショットの差で数える(時計のずれに左右されない)。
  - `status_429`: WARNING `opensearch read failed: operation=... status=429`。429 由来の 503 の裏付けになるのは、この行だけ
  - `timeout`: 同じ `opensearch read failed` の行のうち `kind=timeout`(読み取りのタイムアウト。ステータスなし)
  - `other`: 上の 2 つ以外の `opensearch read failed`(`status=503` や、応答の形の異常による `status=n/a` など)と、503 `unavailable` になりうる次の経路の行(`support.py` の `OTHER_UNAVAILABLE_LOG_MARKERS`。**アプリのコードは import せず文言を文字列で持つ**ので、アプリ側の文言を変えたら直す。出典は `apps/api/src/loreley_api/` 以下の `infrastructure/opensearch/failure.py`(`opensearch rejected a request`。400)・`infrastructure/opensearch/responses.py`(`opensearch mget had failed documents`)・`search/services/unreadable_log.py`(`search document has unreadable fields`)・`search/services/source_list.py`(`search source has unreadable fields`)。読めない値のある文書の除外(`outcome=excluded`)は 503 にならないが、同じ窓にあれば安全側に疑う)
  - `other` の行が増えていたら、429 以外の原因の 503 が混じっているので失敗にする。「`status_429` の行数 ≥ 503 の件数」を満たしていても、`other` が増えていれば失敗になる。実測は、`status_429` の行数から 503 の件数を引いた値を `[observed]`(`status_429_lines_minus_503_responses`)に出す。正の余りは、応答が 503 になっていない失敗(クライアントが待ちきれず切った要求など)か、ほかのクライアントの失敗。負は、読み取りのタイムアウトが 503 の一部を占めたとき
- **再試行を含む 429 の総数**: OpenSearch が数える `thread_pool.search.rejected` と `breakers.*.tripped` の増加(`_nodes/stats/thread_pool,breaker,http`。読み取りだけ)。再試行の途中の 429 は、api のログに出ない(`opensearch` ロガーは ERROR 以上に固定)ので、こちらでしか分からない。総数と最終失敗の件数の差が、再試行で吸収された 429 の目安(opensearch-py は呼び出しを最大 3 回行う)。機能テストは、こちらでの裏付けを**記録するだけ**で必須にしない(拒否は `search` のスレッドプール以外のサーキットブレーカでも起きうる)。
- **Search は、読み取りのタイムアウトも 429 も同じ 503 `unavailable` で返す**ので、応答だけでは区別できない。api のログでは、タイムアウトは `kind=timeout`(`status=n/a`)、429 は `status=429` で分かれる。**機能テストは、`status=429` だけを許容する**(タイムアウトは失敗)。**実測は、過負荷の結果として起きうる読み取りのタイムアウトの 503(`kind=timeout`)も、原因が分かる 503 として許容し、件数を別に記録する**(`final_failures_timeout_in_api_log`)。どちらでもない最終失敗(`status=429` でも `kind=timeout` でもない)が増えたら、実測でも失敗にする。
- 接続の作り直し(urllib3 の "Connection pool is full, discarding connection")は WARNING で、api の `urllib3` ロガーが ERROR 以上に固定されているため、ログに出ない。実測は `_nodes/stats/http` の `total_opened` の増加で観測する(無負荷の同じ長さの時間の増加と並べる)。


## 合成文書の安全条件

Search のシナリオは、検索インデックスのエイリアス(`loreley-documents`)へ**合成文書をテストが直接書く**(アプリの書き込み経路ではない)。理由は、結合テスト用の compose が原本の上限を 64 KiB にしていて、`extract_failed`・日付なし・句読点なしの長い連続・10,001 件などを、実パイプラインでは作れないため(search-api-architecture 13.3)。書き込みの範囲が広い(最大で 10,001 件超)ので、`support.py` の `SyntheticDocumentWriter` に集約し、次の条件を **fail-closed**(確認できなければ書かずに失敗する。**skip にしない**)で守る。

1. **書き込み先が `loreley-it` の専用スタックの OpenSearch である**ことを、セッションに 1 回(`synthetic_documents` フィクスチャ。最初に使われたとき)確認する。確認の方法(`verify_loreley_it_opensearch`):
   - `LORELEY_IT_OPENSEARCH_URL` が `http://127.0.0.1:<ポート>` である(`localhost`・他のホスト・https は拒否する。`localhost` は `::1` などに解決されて、同じポートを使う別のプロセスへ書くおそれがあるため。スクリプトと既定の接続先は 127.0.0.1)
   - `docker ps` で、ラベル `com.docker.compose.project=loreley-it` と `com.docker.compose.service=opensearch` を持つ**実行中のコンテナがちょうど 1 つ**あり、`docker inspect` でも同じ 2 つのラベルを持つ
   - そのコンテナが、ホストの `127.0.0.1:<接続先のポート>` をコンテナの 9200 に publish している(同じポートを別のアプリ(別プロジェクトの OpenSearch・Fess など)が使っていても、接続先がそちらでないことを確かめる)
   - 接続先の `GET /` の `name`(ノード名)が、そのコンテナの `Config.Hostname` と一致する(compose は `node.name` を指定しないので、ノード名はコンテナのホスト名になる)。接続先がそのコンテナの OpenSearch であることを、応答の側から確かめる
   - 検索インデックスのエイリアスが、ちょうど 1 つの索引(実体 `loreley-documents-000001`)を指している
   - docker を実行できない・上のどれかを満たさない・確認できないときは `SyntheticWriteRefusedError`(`AssertionError`)。書き込みの口(`SyntheticDocumentWriter`)が作られないので、合成文書を使うテストは**エラーで止まる**
2. **`source_id` は `it-search-` で始まり、実行ごとに一意**(`new_source_id`。`unique_id` の流儀)。書き込み・削除・件数の確認は、その実行で作った `source_id` 以外を拒否する。
3. **削除は、その `source_id` との完全一致(`term`)だけ**(`_delete_by_query`)。前方一致・ワイルドカード・全件削除の口を持たない。
4. **削除後に refresh し、残存件数が 0 件であることを確認する**。各テストの `finally`(`owned_source` の終わり)と、セッションの最後(`cleanup_all`。作った `source_id` を全部もう一度消して 0 件を確認する)の 2 段で行う。
5. **書き込み先は検索インデックスのエイリアスだけ**(`POST /loreley-documents/_bulk`。文書の行に `_index` を書かない)。ジョブ・データソース・削除記録の索引・ロックには書かない。エイリアスは単一の索引を指していて `is_write_index` は不要で、エイリアス経由の書き込みができる(実機で確認)。Indexer の書き込みと同じ経路で、実体の索引名を使わない。
6. **Bulk(`_bulk`)で投入する**(1 リクエスト 1,000 件または本文の合計 16 MiB までずつ。10,001 件や 5 MiB 級の文書を 1 回で送らない)。文書の形は Indexer が書く形(`build_source`)に合わせる(`source_id`・`document_id`・`external_id`・`title`・`content`・`summary`・`url`・`path`・`index_status`・`truncated`・`source_updated_at` ほか。`dynamic: strict` なので `search-index.json` の項目だけ)。`create` で書くので、同じ ID の既存の文書を上書きしない。

障害系の確認用の文書(AIT-90〜92 の `search_probe_document`)も同じ書き込み口を使い、停止区間を抜けて復旧した後に消す。

**Linux の CI では初回実行で確認する**(安全条件 1 のノード名 = コンテナのホスト名、`HostIp` が `127.0.0.1` になる前提は macOS・compose v2.3.3 でだけ確認した)。安全条件が通らないと、合成文書を使うテスト(SIT と、`search_probe_document` を使う AIT-90〜92)が ERROR になる(fail-closed)。原因は拒否メッセージの値(publish の一覧、ノード名とホスト名)で分かる。

**`it-search-` で始まる `source_id`**: 合成文書のためだけの専用の名前。実パイプラインで索引する文書(`it-src-`・`it-q-` など、フィクスチャが作るソース)はこれを使わない。SIT-92 は、合成文書を持たせるために `it-search-sources-…` のデータソースを EP-03 で登録する(登録は Admin API の操作で、ソース設定は削除しない。他のテストと同じ)。**テストが終わると、`it-search-` で始まる `source_id` の文書は 0 件になる**(登録したソース設定は残る)。

## テスト設計上の注意

- **データの分離**: `source_id` はテストごとに作る(`it-` で始まり、半角英数字・`-` だけ。フィクスチャ `source_id`)。テストはデータ(OpenSearch 上のソース・文書・記録)を**削除しない**(削除を確認する AIT-60・AIT-61・AIT-91 と、合成文書(`it-search-`。上の安全条件)を除く)。後始末はスタックごと `down -v` で消すことに任せている。EP-15 のテスト(AIT-78)は、データは変えないが、`_flush`・`_refresh` の実行(flush・refresh の回数が増える)と、スクロールのコンテキスト(`?scroll=1m`。1 分で消える)の副作用を起こす。**開発用のスタックに向けて実行しない**
- **取り消せる間への依存(AIT-23)**: 終了通知の送信より前に取り消す必要があるため、400 件の登録(20 件ずつ 20 バッチ)のうち、100 件に達した直後に取り消す。残りのバッチの登録より取り消しが遅い環境では、見逃したことが分かるメッセージで失敗する
- **窓への依存(AIT-20・50・60)**: 実行中のジョブを観測・操作できるのは、ジョブがロックを持つ間だけ。Crawler は終了通知の直後に Indexer の削除結果を 1 回読み、その後ポーリング間隔ごとに読むため、ロックを持つ時間はほぼその間隔になる。そこで `compose.test.yaml` で Crawler のポーリング間隔を **10 秒**(Crawler IT は 2 秒)にして、HTTP 数回の操作(1 秒未満)が収まる窓を作っている。Indexer の削除ワーカーの走査間隔は **5 秒**(既定 2 秒、Crawler IT は 1 秒)にしている。これは、Crawler の最初の確認までに Indexer の削除が終わって窓が閉じる競合に備える保険で、実測では削除ワーカーは終了通知の受理で起床し、`crawl_started_at` から削除判定の開始まで 0.4〜1.1 秒だった(走査間隔を待たない)。5 秒にした効果は未検証で、値を変えたときは再検証が要る。クロール 1 回は約 10〜12 秒かかる。操作の前に `running`(AIT-50 は `finish_notice.send_started_at` も)を観測し、窓を見逃したときは、見逃したことが分かるメッセージで失敗する。極端に遅い環境では失敗しうる。値を変えるときは、`compose.test.yaml` のコメントと `support.py` の待ちの定数も確認する
- **検索で読む EP の反映遅れ**: EP-01・09・11、EP-02 の最終クロール・最終完了時刻(`last_completed_at`)・文書数は、検索で読むので、書き込みの反映が遅れうる。設計(AAA-P-6)は、遅れを**最大約 1 秒と推測**している(`refresh_interval` が既定の 1 秒のはずという推測)。この IT では、少なくとも 1 回の取りこぼし(EP-03 直後の EP-01 でソースが見えない)を観測したが、**最大遅延は測っておらず、`refresh_interval` の設定値も読んでいない**(結果文書 4.4・5.3)。ID 指定で読む EP-10 のジョブ本体とロックは即時。待ちの方針: **確認する値は、読む EP ごとに待ち条件に含める**(間隔 0.3 秒・上限 10 秒でポーリングしてから確認する。アサートの値は曲げない)。AIT-20 の不安定さ(結果文書 4.6 の 4 回目の失敗)は、この条件の不足(`last_completed_at` と文書数を待ち条件に入れていなかった)だった。EP-10 の `latest_for_source`・`rerunnable`(再実行の可否)、EP-02 の `delete_job` は、テストのコメントでは検索の結果から導くとされ、これらも待ち条件に含めている
- **OpenSearch への直接書き込みは前提作りだけ**: 次の 2 か所に限る(Search の合成文書は別。上の「合成文書の安全条件」)。判定は Admin API と実 Crawler の応答で行う。形式は crawler-architecture 3.3・5.1 と `infra/opensearch/schema/jobs.json` に合わせている。**Crawler・Indexer の内部の記録形式に依存する**(形式が変わるとテストが壊れ、変更に気づける)
  - AIT-51: 孤児ロック(終端ジョブの `job_id`、2 時間前の `acquired_at`)。Crawler は起動時の回復で自分のロックを消すため、実 Crawler には孤児ロックを作らせられない
  - AIT-41: スキップ記録 2 件。取得の権限エラーを macOS の bind mount で確実に作れないため。Crawler が書いた記録との形式の照合(AAPI-U-7)は未検証
- **TTL は実時間で待つ**: AIT-21 は `last_seen_at` を書き換えず、ttl 15 秒のソースで実際に期限切れになるまで待つ(Admin API の `/healthz` の `Date` ヘッダを現在時刻に使い、ホストの時計のずれを避ける)
- **実行中はホスト(Mac など)をスリープさせない**: 実行中にホストが止まるとコンテナも止まり、Crawler のロックのリースが切れて `lock_lost`(`lease_expired`)でクロールが失敗する、と推定している。2026-11-25 に、AIT-60 が `lock_lost`(`lease_expired`)で失敗した実行が 1 回あった。**原因はスリープと推定**(スリープの記録はない)。根拠は、pytest の経過が 318.78 秒なのに実行全体の壁時計が約 1 時間 42 分で、Crawler のログが約 1 時間 38 分途切れていたこと(結果文書 4.6)。Mac では `caffeinate -i scripts/run-api-integration-test.sh` のように実行するとよい。`caffeinate -i` 付きの 6 回(結果文書 4.6 の 3〜8 回目)では `lock_lost` は出ていない
- **待ちは上限つきのポーリング**(`support.py` の `poll_until`): ジョブの終了 90 秒、`running` の観測 30 秒(間隔 0.2 秒)、ロックの解放 30 秒、アイドル待ち 120 秒、サービスの復旧 300 秒、検索の反映 10 秒。`sleep` に頼らない
- **テスト間の独立**: `conftest.py` が各テストの前後で、実行中・実行待ちのジョブが 0 になるのを待つ(Job Runner は直列で、前のテストのジョブが次の窓を乱すため)。障害系は最後のファイル(`test_90_*`)に集め、止める区間の外でだけこの待ちが動く
- **api は検索対象の文書を mount しない**: Crawler だけが `tests/integration/api/data` を `:ro` で `/data/documents` に mount する。EP-13 の `web` は、fixture ではなく実 `web`(Nginx)を api が `http://web:80/admin/` で確認した結果で、`normal` になる
- **EP-13 の `reason` など、設計が複数の値を許す箇所**は、どちらも受け入れ、実測値を `[observed]` で出力する
- **実機が設計と違ったとき**: テストを実機に合わせて変えず、発見事項として扱う(設計書の改版はユーザー判断)
- **セキュリティ**: api は認証がなく、`127.0.0.1:8080` だけに publish する(破壊的操作を含む)。結合テストのスタックでも `0.0.0.0` へ公開しない。api の `8080` と Crawler の `8001` は、テスト用の上書き(`compose.test.yaml`)だけが `127.0.0.1` に publish する(本番用の `compose.yaml` は公開しない)。本番用の `compose.yaml` が `127.0.0.1:8090` に publish する `web` は、IT でも有効になる(テストは `web` 経由では呼ばない)。詳細は `deploy/compose/README.md` の公開範囲の注意(HO-40・41)

### 障害系の安全策(AIT-90〜93)

障害系は、実コンテナを止めるため、次の制限をかけている(`support.py` の `ComposeControl`)。Search の 3 エンドポイントの確認は、この停止区間に足しただけで、停止・起動の周回は増やしていない。

- 操作できるのは、プロジェクト `loreley-it` と compose ファイル 2 つ(定数で固定)に対する **`stop`・`start`** と、guest の確認(AIT-03・89)で使う **`api` の作り直し(`recreated_api`。抜けるときに元の環境変数で作り直す)・`opensearch-init` の再実行**だけ。引数リストで `docker compose` を実行し、shell は使わない。`subprocess` にはタイムアウトを付ける
- 止めてよいサービスは**許可リスト `api`・`crawler`・`indexer`・`opensearch`・`web` だけ**。`opensearch-init` や他のプロジェクトのコンテナは、docker を呼ぶ前に `ValueError` になる
- 止める区間は `compose_control.stopped(...)`。テストが途中で失敗しても、区間を抜けるときに `finally` で必ず `start` し、healthy になるまで待つ(上限 300 秒。OpenSearch の停止後は opensearch・indexer・crawler・api の 4 つ。`web` の停止後は web)。復旧に失敗したときは例外にする
- `LORELEY_IT_ALLOW_COMPOSE_CONTROL=1` がないと、コンテナを操作するテストは skip する(pytest を直接実行したときに、意図せずコンテナを止めないため)。スクリプトが渡す

## `data/` と後始末

- `tests/integration/api/data/` は、Crawler に `:ro` で mount する検索対象の文書の置き場(コンテナ内 `/data/documents`)。**`.gitignore` 済み**。テストは `data/<source_id>/` を作って文書を置き、テストの終了後に削除する(`support.py` の `SourceDirectory`)。ファイルは 0644、ディレクトリは 0755(Crawler は uid 10001 で動くため)
- スクリプトは、起動前に `data/` を作って `chmod 755` し、終了時に `compose down -v --remove-orphans` のあとで削除する(使用中の mount 元を消さないため)。`compose down` が失敗したときは、コンテナが残っている可能性があるので `data/` を**削除せず**、手動で消すよう案内する。`--keep` のときはスタックと `data/` を残し、後始末のコマンドを表示する
- **事前確認で中止する条件**(排他ロックを取ったあと。何も消さず終了コード 1。スタックにもボリュームにも `data/` にも触れない): (1) `loreley-it` のコンテナの残り(停止中を含む。`docker ps -a` が失敗して確認できないときも中止)、(2) `loreley-it` の名前付きボリュームの残り(`docker volume ls` が失敗して確認できないときも中止)、(3) 空でない `data/`(権限などで内容を確認できないときも中止)、(4) ホストのポート 9203・8000・8001・8080・8090 の使用中。終了時の `down -v` と `rm -rf` が、前回 `down`(`-v` なし)で止めただけのボリュームや、利用者が `data/` に置いたファイルを消さないため。ポートの使用中は、使っている Docker コンテナと `lsof` の結果を表示する(止めはしない)
- メンテナンスフラグが残ったとき(`loreley-jobs` の `maintenance` 文書。中断した実行の後)は、次の実行が conftest で終了コード 2 になる。スタックごと作り直す(`down -v --remove-orphans`)か、`curl -X DELETE http://127.0.0.1:9203/loreley-jobs/_doc/maintenance` で消す。この IT のテスト自身はメンテナンスフラグを書かないので、通常は残らない

## 未実施(スコープ外)

次は、このテストでは確認していない主なもの。**完全な一覧は [admin-api-integration.md](../../../docs/v0.x/test-results/admin-api-integration.md) の 7 章、申し送り項目別の判定は同 4.4**。

- EP-09 の複数ページ(26 件以上のジョブが必要)、10,000 件の窓、一部シャード障害、複数ノードの `cat.*`・`relocating`
- `stalled=true`・`lease_expired` などのロック状態、同時実行上限・期限後のスレッド(AAA-U-7・10)、`ClientDisconnect`
- 入れ子のマウント・`root_path`(BAPI-U-2)、AAPI-U-7(Crawler が書いたスキップ記録の `existence`)、`summary_pending`(LLM 要約の実装後)
- EP-07 の、終了通知の送信前の実行中取消(`cancel_after_finish_notice=false`。登録途中は `partial=true`)、ソース削除でのスキップ記録の削除(AIT-60)
- EP-15 の、OpenSearch の認証・TLS を有効にした環境での動作と、権限を絞った OpenSearch ユーザーでの 403(`status` に入ること)(この IT の OpenSearch は認証なし・HTTP)
- Search の、search-api-architecture 13.5(ログに `q`・`source_ids`・`document_id` が出ない)と 13.7 の一部(全角空白のみの `q`)は、api の単体テストで確認し、**結合テストでは確認していない**(`ー`・半角カナは SIT-120、101 コードポイントの 400 は SIT-94 で確認する)

## ファイル構成

| パス | 内容 |
| --- | --- |
| `pyproject.toml` / `uv.lock` | テスト専用の依存(`pytest`・`httpx`。dev に `ruff`)。アプリの依存とは分けている。`uv.lock` で固定している |
| `compose.test.yaml` | テスト用の上書き(原本の上限、Crawler のポーリング間隔、Indexer の走査間隔、Crawler・api の publish、`web`・api の healthcheck の間隔)。`deploy/compose` には混ぜない。Crawler・Indexer の IT 用とは別で、重ねない |
| `conftest.py` | フィクスチャ(`synthetic_documents`・`search_probe_document` を含む)と、起動済みのスタックへの疎通確認・メンテナンスフラグの残りの確認、各テスト前後のアイドル待ち |
| `support.py` | Admin API・Search API のクライアント、OpenSearch の検証ヘルパ(読み取りと前提作りの書き込み)、Search の合成文書の書き込み(`SyntheticDocumentWriter`・接続先の確認 `verify_loreley_it_opensearch`)、`document_id` の独立実装(アプリのコードは import しない)、待ちのヘルパ、検索対象ディレクトリ、障害系の `ComposeControl` |
| `samples/` | 固定のサンプル文書([samples/README.md](samples/README.md)) |
| `test_*.py` | シナリオ別のテスト(上の表)。`test_85_*`・`test_86_*` は環境変数(`LORELEY_IT_SEARCH_HEAVY`・`LORELEY_IT_SEARCH_MEASURE`)で有効にしたときだけ動く |
| `data/` | 実行中の検索対象の文書(実行時に作られ、終了時に削除される。`.gitignore` 済み) |
| `results/` | スクリプトの実行ログ(`.gitignore` 済み) |

このディレクトリの外の `scripts/lib/it-common.sh` は、4 本の実行スクリプト(`scripts/run-{api,crawler,indexer,mcp}-integration-test.sh`)の共通処理(排他ロック・事前確認・起動と待機・後始末)。
