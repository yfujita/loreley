# Loreley Indexer

社内ドキュメントの登録・削除判定・削除実行・要約生成を担うコンポーネント。Crawler から HTTP で呼ばれる。設計は `docs/v0.x/system-design/indexer/`(`indexer-architecture-v0.13.md` とその追補 `indexer-architecture-v0.14.md`(2 つを組で以下 arch)、`indexer-api-v0.9.md`(以下 api)、`indexer-module-structure-v0.6.md`)を正とし、本書は起動・設定・運用の要点をまとめる。

## 1. 概要

- **責務**: 抽出・正規化(txt / Markdown / HTML / PDF / Word / Excel / PowerPoint / CSV / TSV。9 章)と検索インデックスへの登録、`last_seen_at` の部分更新、クロール結果(`loreley-deletions`)の管理、削除の判断・実行(Deletion Manager)、要約生成。検索インデックスと削除記録を書き換える唯一のコンポーネント
- **MVP の前提**: 単一ホスト・単一 Indexer・直列実行・認証なし。ソース単位のロック・削除ワーカー・起床通知はプロセス内にあり、**複数プロセス・複数 Indexer は対象外**(arch 13.2)
- **認証・認可がない**: Crawler と同じ内部ネットワークにだけ置き、ホストや外部に公開しない(api 3.1)。`DELETE` でソースの文書の全削除まで呼べる
- **他モジュールとの関係**: Crawler とメッセージブローカーなしで HTTP で直接通信する(本書 4 章)。OpenSearch の検索インデックス(`loreley-documents`)と Store 層(`loreley-deletions`、`loreley-jobs`)に読み書きする。`loreley-jobs`(ロック・メンテナンスフラグ)は**読み取りのみ**。Indexer はインデックスの作成・マッピング定義をしない
- **要約**: 既定は無効。有効にすると、OpenAI 互換 API の LLM に文書のタイトルと本文の先頭を送る(7 章)

## 2. 起動方法

### ローカル

Python 3.12 と [uv](https://docs.astral.sh/uv/) を使う。

```sh
cd apps/indexer
uv sync
LORELEY_INDEXER_OPENSEARCH_URL=http://localhost:9203 uv run python -m loreley_indexer.main
```

compose は OpenSearch をホストに公開しない。先に [OpenSearch を一時的に publish する手順](../../deploy/compose/README.md#opensearchindexer-を一時的に-publish-する開発用)で 9203 に出す。

`python -m loreley_indexer.main` は単一プロセスで uvicorn を起動する(`--workers`・`--reload` は使わない)。既定の待ち受けは `127.0.0.1:8000`。

### Docker

ビルドコンテキストは `apps/indexer`。

```sh
docker build -t loreley-indexer apps/indexer
docker run --restart unless-stopped \
  --network <OpenSearch と共通のネットワーク> \
  -p 127.0.0.1:8000:8000 \
  -e LORELEY_INDEXER_OPENSEARCH_URL=http://opensearch:9200 \
  loreley-indexer
```

- **認証がないので、外部に公開しない**(1 章)。上の例は、ポートをホストのループバック(`127.0.0.1`)にだけ publish している。Crawler とは同じ Docker ネットワークで通信するなら、ポートは publish しなくてよい。`0.0.0.0` への publish(`-p 8000:8000`)はしない
- `--rm` は、再起動ポリシーと併用できない(Docker がエラーにする)ので付けていない。`--network` は、`http://opensearch:9200` のような名前を解決するために、OpenSearch と同じネットワークを指定する
- OpenSearch に到達できないと、起動時の処理(5 章)が失敗してプロセスが終了する。再起動ポリシー(`--restart unless-stopped` など)を付ける。Compose なら、OpenSearch の `depends_on`(`condition: service_healthy`)で起動を待たせる
- イメージは Python 3.12(slim。ベースイメージはタグとダイジェストで固定。運用は `Dockerfile` の冒頭のコメント)で、依存は `uv.lock` から入れる(dev 依存は含まない)。**非 root(uid 10001)** で動く。ビルドツールは最終イメージに含まれない
- コンテナでは `LORELEY_INDEXER_HTTP_HOST=0.0.0.0` が設定済み(既定の `127.0.0.1` では外から届かない)。`LORELEY_INDEXER_HTTP_PORT` を変えたら、公開するポートも合わせる
- 接続先・認証情報などの設定は、イメージに焼き込まず実行時に環境変数で渡す(Docker の secrets や `_FILE` 形式は読めない)。環境変数は `docker inspect` で見えるので、その権限を絞る
- `HEALTHCHECK` は `GET /healthz`(間隔 15 秒、タイムアウト 5 秒、再試行 3 回)。起動時の整理が終わるまで 503 で、uvicorn も接続を受け付けないため、`--start-period` を **120 秒**にしている。OpenSearch の 1 リクエストは最大 `OS_REQUEST_TIMEOUT_SECONDS` ×(1 + `OS_TRANSPORT_MAX_RETRIES`)= 既定 30 × 3 = 90 秒かかり、起動時の整理は複数のリクエストなので、OpenSearch の遅延が続くと 120 秒を超えうる。起動が遅い環境や、タイムアウト設定を伸ばしたときは、`--start-period` も伸ばす。実測(1 台の開発用 Mac。Docker VM は CPU 2・メモリ約 3.8 GiB)では、`docker restart` 後の healthy 表示は interval の分だけ遅れて約 16 秒後だった
- `HEALTHCHECK` のホストは `127.0.0.1` 固定。`HTTP_HOST` を特定の IP や IPv6 に変えるなら、`HEALTHCHECK` も合わせる
- **クロール中に Indexer を再起動・停止しない**: Crawler の再試行(待ち合計約 3 秒)が Indexer の再起動(停止から受付再開まで約 4〜5 秒)より先に尽き、ジョブが約 3〜5 秒後に `failed`(`indexer_unavailable`)になる(実測。失敗したらクロールを再実行する。Indexer 専用の再試行は #71)
- 停止は SIGTERM(`docker stop`)。停止の挙動は 5 章。猶予は **30 秒以上**にする(Docker の既定 10 秒では、実行中の削除バッチの完了待ちが足りないことがある)

### 開発

```sh
cd apps/indexer
uv sync                      # dev 依存(pytest、ruff)を含めて入れる
uv run pytest
uv run ruff check
uv run ruff format --check
uv lock --check              # uv.lock が pyproject.toml と一致していること
```

## 3. 設定(環境変数)

設定は環境変数のみ(`.env` は読まない)。接頭辞は `LORELEY_INDEXER_`。値の形式が不正、または上限を超えると起動に失敗する。

起動時の設定エラーは、`invalid settings: opensearch_url: missing; http_port: less_than_equal` のように、**フィールド名と検証の種別だけ**を標準エラー出力に出して終了する(終了コード 1。最大 10 件)。値は、秘密値(`OPENSEARCH_PASSWORD` など)の漏洩を防ぐため出さない。設定どうしの整合条件の違反は、フィールド名の代わりに `settings: raw_bytes_above_batch_bytes` のように検証名が出る。

**数値の既定値は設計書で未決のため仮値**(arch 15.7、K39)。実測して決める前提で、無制限のリトライ・メモリ使用にならないよう、すべて上限を設けている。上限を超える値は設定できない。整数の項目の下限は、特記がなければ 1(秒などの小数は 0 より大きい値)。 ただし OpenSearch のタイムアウト・再試行の既定値と、compose の停止猶予は、2026-12 の見直しで実測・計算により確認済み(`indexer-architecture-v0.11.md` の 15.8)。

### 必須・接続

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `OPENSEARCH_URL` | (必須) | OpenSearch の URL。認証情報を URL に埋め込む、または URL を解釈できない(ポートが数値でないなど)と、固定文 `invalid OpenSearch connection settings (...)` で起動に失敗する(URL の値は出さない。認証情報は下の項目で渡す) |
| `OPENSEARCH_USERNAME` | なし | Basic 認証のユーザー名。`..._PASSWORD` と**両方**を指定したときだけ認証する |
| `OPENSEARCH_PASSWORD` | なし | パスワード(秘密値。ログでは伏せる) |
| `OPENSEARCH_VERIFY_CERTS` | `true` | TLS 証明書の検証 |
| `OPENSEARCH_CA_CERTS_PATH` | なし | CA 証明書のパス |
| `OS_REQUEST_TIMEOUT_SECONDS` | 30 | リクエストのタイムアウト(秒。0 より大きく 300 以下) |
| `OS_TRANSPORT_MAX_RETRIES` | 2 | 接続エラー・タイムアウト・502/503/504 の再試行回数(0〜5) |
| `OS_DELETE_BY_QUERY_TIMEOUT_SECONDS` | 600 | `delete_by_query` 専用のタイムアウト(秒。0 より大きく 3,600 以下)。専用クライアントはタイムアウトや 5xx で自動再送しない |
| `SEARCH_INDEX_NAME` | `loreley-documents` | 検索インデックス(エイリアス想定)の名前(仮名) |
| `DELETIONS_INDEX_NAME` | `loreley-deletions` | 削除記録のインデックス名(仮名) |
| `JOBS_INDEX_NAME` | `loreley-jobs` | ジョブ・ロック・メンテナンスフラグのインデックス名(仮名。読み取りのみ) |

### HTTP・ログ

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `HTTP_HOST` | `127.0.0.1` | 待ち受けアドレス(コンテナのイメージでは `0.0.0.0`) |
| `HTTP_PORT` | 8000 | 待ち受けポート(1〜65,535) |
| `LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR`(大文字小文字は区別しない) |

### サイズ上限(登録・抽出)

| 環境変数 | 既定 | 上限 | 説明 |
| --- | --- | --- | --- |
| `MAX_RAW_BYTES` | 20 MiB(20,971,520) | 100 MiB | 原本 1 件の上限(デコード後) |
| `MAX_BATCH_DOCUMENTS` | 50 | 500 | バッチ 1 回の文書数 |
| `MAX_BATCH_BYTES` | 64 MiB(67,108,864) | 256 MiB | バッチ 1 回のデコード後の合計 |
| `MAX_REQUEST_BODY_BYTES` | 100 MiB(104,857,600) | 512 MiB | リクエストボディ(base64 のまま)の上限 |
| `MAX_CONTENT_BYTES` | 5 MiB(5,242,880) | 50 MiB | 抽出後の本文の上限(UTF-8。超えると切り詰めて `truncated`) |
| `MAX_LAST_SEEN_IDS` | 1,000 | 10,000 | `last-seen` の `document_ids` の件数 |

下限は、いずれも 1 以上。

### 競合・再試行

| 環境変数 | 既定 | 上限 | 説明 |
| --- | --- | --- | --- |
| `WRITE_CONFLICT_MAX_REREADS` | 3 | 10 | 409 のときの読み直し回数(下限 1)。超えると `write_conflict` |
| `UPDATE_RETRY_ON_CONFLICT` | 3 | 10 | `last_seen_at` の Update の `retry_on_conflict`(下限 0) |
| `DELETE_BY_QUERY_MAX_RERUNS` | 5 | 20 | ソース削除 2 の `delete_by_query` の再実行回数(最初の 1 回に加えて。下限 1) |
| `RETRY_BACKOFF_INITIAL_SECONDS` | 1.0 | 60 | 削除エラー・要約の再試行の待ち(初回。秒。0 より大きい。ジッタあり) |
| `RETRY_BACKOFF_FACTOR` | 2.0 | 10 | 待ちの倍率(下限 1) |
| `RETRY_BACKOFF_MAX_SECONDS` | 30.0 | 300 | 待ちの上限(秒。0 より大きい) |

### 削除

| 環境変数 | 既定 | 上限 | 説明 |
| --- | --- | --- | --- |
| `SKIP_OVERSIZE_ID_LIMIT` | 10,000 | 100,000 | 終了通知の 2 つの ID 一覧(スキップ・サイズ超過)の合算件数の上限。超えると一覧を保存せず、`validation_failed` になる |
| `DELETION_BATCH_SIZE` | 100 | 1,000 | 削除 1 バッチの文書数 |
| `DELETION_RETENTION_COUNT` | 20 | 1,000 | ソースごとに残す終端状態の削除結果の件数 |
| `MAX_DELETION_TARGETS` | 200,000 | 2,000,000 | 削除対象の件数の上限。超えると `failed`(`delete_error`) |
| `SEARCH_AFTER_PAGE_SIZE` | 1,000 | 10,000 | `search_after` の 1 ページの件数 |
| `DELETION_POLL_INTERVAL_SECONDS` | 2.0 | 60 | 削除ワーカーの走査間隔(秒。0 より大きい) |
| `DELETION_POLL_BACKOFF_MAX_SECONDS` | 300.0 | 3,600 | 連続失敗時の走査間隔の上限(秒。0 より大きい) |
| `DELETE_ERROR_RETRY_ATTEMPTS` | 3 | 10 | 削除エラーの総試行回数(初回を含む。下限 1) |
| `DISCARD_MAX_ATTEMPTS` | 20 | 100 | ソース削除 1 の試行ラウンド数(下限 1) |

### 要約

| 環境変数 | 既定 | 上限 | 説明 |
| --- | --- | --- | --- |
| `SUMMARY_ENABLED` | `false` | — | 要約生成の有効化。`true` にすると、文書のタイトルと本文の先頭が接続先に送られる(7 章) |
| `LLM_BASE_URL` | なし | — | 接続先。`/v1` まで書く(`{値}/chat/completions` を呼ぶ)。有効時は必須 |
| `LLM_API_KEY` | なし | — | API キー(秘密値。ログでは伏せる)。未設定なら `Authorization` を送らない |
| `LLM_MODEL` | なし | — | モデル名。有効時は必須 |
| `SUMMARY_CONCURRENCY` | 1 | 8 | 要約生成の並列数 |
| `SUMMARY_MAX_ATTEMPTS` | 3 | 10 | LLM 呼び出しと書き戻しの試行回数 |
| `SUMMARY_QUEUE_SIZE` | 100 | 10,000 | 生成依頼キューの長さ。満杯なら断り、再走査に委ねる |
| `SUMMARY_RESCAN_PAGE_SIZE` | 100 | 1,000 | 再走査で `pending` を列挙する 1 ページの件数 |
| `SUMMARY_RESCAN_MIN_INTERVAL_SECONDS` | 60.0 | 3,600 | 再走査の最短間隔(秒。0 より大きい) |
| `SUMMARY_RESCAN_MAX_INTERVAL_SECONDS` | 3,600.0 | 86,400 | 再走査の間隔の上限(秒。0 より大きい) |
| `LLM_TIMEOUT_SECONDS` | 60.0 | 600 | LLM のタイムアウト(秒。0 より大きい)。接続・読み取りなどの段階ごと。2xx の応答の本文の読み取りには、全体の期限としても使う |
| `LLM_MAX_COMPLETION_TOKENS` | 4,096 | 128,000 | 1 回の出力トークン数の上限(推論トークンを含む。仮値。下限 1) |
| `SUMMARY_INPUT_MAX_CHARS` | 30,000 | 1,000,000 | LLM に渡す本文の先頭からの文字数(下限 1) |

### 設定どうしの整合条件

次を満たさないと起動に失敗する。

- `MAX_RAW_BYTES` ≤ `MAX_BATCH_BYTES`
- `MAX_BATCH_BYTES` × 4/3 ≤ `MAX_REQUEST_BODY_BYTES`(base64 は元の約 4/3 倍になる。バッチ合計の上限まで届くリクエストが、ボディの上限で先に拒否されないように)。したがって `MAX_BATCH_BYTES` を 75 MiB より大きくするなら、`MAX_REQUEST_BODY_BYTES` も上げる(既定の 100 MiB の場合)。`MAX_RAW_BYTES` を 64〜75 MiB にするときに上げる必要があるのは、`MAX_BATCH_BYTES` だけ
- `SUMMARY_RESCAN_MAX_INTERVAL_SECONDS` ≥ `SUMMARY_RESCAN_MIN_INTERVAL_SECONDS`
- `DELETION_POLL_BACKOFF_MAX_SECONDS` ≥ `DELETION_POLL_INTERVAL_SECONDS`

`SUMMARY_ENABLED=true` のときは、次も検査する(空文字は未設定とみなす。無効なら検査せず、通信もしない。通信による確認はしない)。

- `LLM_BASE_URL` は `http` か `https` で、ホストがあり、ポートが妥当で、認証情報・クエリ・フラグメント・空白を含まない
- `LLM_MODEL` がある
- `LLM_API_KEY` は、空白・制御文字・非 ASCII を含まない

## 4. API

契約の詳細(項目・条件・冪等性)は api(`indexer-api-v0.9.md`)を参照。パスとメソッドは設計書の案のとおり。

| API | メソッドとパス | 成功時の応答 |
| --- | --- | --- |
| 開始通知 | `POST /crawls/start` | 200 `{"crawl_id", "status": "running"}` |
| 終了通知 | `POST /crawls/{crawl_id}/finish` | 202(ボディなし) |
| Status | `GET /crawls/{crawl_id}` | 200 削除結果の状態(項目は api 4.5。値のない項目は省く) |
| バッチ登録 | `POST /sources/{source_id}/documents:batch` | 200 `{"results": [...]}`。文書ごとに `status` が `ok`(`change`: `created` / `updated` / `unchanged`、`extract_failed`)または `failed`(`failure_type`: `document_rejected` / `lock_not_owned` / `write_conflict` / `update_conflict` / `oversize`、`message`。扱いは 6 章) |
| `last_seen_at` 部分更新 | `POST /sources/{source_id}/last-seen` | 200 `{"results": [{"document_id", "result"}]}`(`updated` / `unchanged` / `not_found` / `update_conflict` / `lock_not_owned`) |
| ソース削除 1(破棄) | `POST /sources/{source_id}/deletions:discard` | 200 `{"discarded_crawl_ids": [...]}`。実行中の削除バッチの終了後に返る |
| ソース削除 2(文書の全削除) | `DELETE /sources/{source_id}/documents` | 200 `{"deleted_count": n}` |
| ソース削除 3(削除記録の削除) | `DELETE /sources/{source_id}/deletion-records` | 200 `{"deleted": true/false}` |
| ヘルスチェック(契約外) | `GET /healthz` | 200 `{"status": "ok"}` |

- 文書単位の結果は HTTP 200 の本文で返し、リクエスト全体の失敗だけ HTTP エラーにする
- エラー本文は共通形式 `{"error": {"code", "message", "retryable"}}`。`message` は固定文か、検証エラーの位置と型だけで、リクエストの値(本文・ID・秘密値)は含まない

| HTTP | `code` | 意味 |
| --- | --- | --- |
| 400 | `invalid_request` | 形式不正(サイズ上限超過を含む。413 は使わない) |
| 404 | `crawl_not_found` | Status の対象なし |
| 404 | `not_found` | 未定義のパス |
| 405 | `method_not_allowed` | 未定義のメソッド |
| 上記以外 | `http_error` | 上記以外の Starlette の HTTP 例外(HTTP ステータスはそのまま) |
| 409 | `crawl_already_finished`、`crawl_start_conflict`、`stale_crawl_started_at` | 開始通知の拒否 |
| 409 | `crawl_not_started`、`crawl_source_mismatch`、`crawl_started_at_mismatch`、`crawl_already_closed`、`crawl_finished` | 登録・`last-seen` の受理条件の拒否(1 件も書かない) |
| 409 | `finish_source_mismatch`、`finish_content_mismatch` | 終了通知の拒否 |
| 409 | `lock_not_owned` | ソース削除 2・3 のロック不所有(書かない) |
| 500 | `internal_error` | 想定外の異常 |
| 503 | `unavailable`(`retryable=true`) | OpenSearch の全体異常、起動時の整理が終わるまで |

## 5. 起動・停止の挙動

起動順(module 5.6。障害時の扱いは arch 12 章):

1. 設定の読み込み。要約が有効で LLM の接続設定が欠けているか不正なら起動を失敗させる(3 章。プロキシ・証明書の環境設定が不正で LLM のクライアントを作れないときも、固定文で失敗する)
2. OpenSearch のクライアント(通常用と `delete_by_query` 専用の 2 つ)と、LLM のクライアント(要約が有効なときだけ)の作成
3. **起動時の整理**: `finish_received_at` があり終端状態でない削除結果(待機中・判定中・実行中)を `failed`(理由 `indexer_restart`)にする。**再起動前に受理した削除は再開されず、削除は次のクロールに委ねる**(保存した ID 一覧は同じ書き込みで削除する)。`finish_received_at` のない `running` は触れず、次の開始通知で `superseded` になる
4. 削除ワーカーの起動(整理より先に始めると、再起動前の削除を再開してしまう)
5. 要約ワーカーの起動(有効時のみ。起動時の再走査の要請を含み、受け付けと並行して進む)
6. HTTP の受け付けの開始

**1〜5 が終わるまでは、`/healthz` を含むすべてのパスが 503 `unavailable`(`retryable=true`)を返す**(二重の防御。実際には uvicorn がアプリケーションの起動完了まで接続自体を受け付けないので、外からは接続拒否に見える)。

停止(SIGTERM)は逆順: 受け付けを止め、要約ワーカー、削除ワーカーの順に止め、OpenSearch と LLM の接続を閉じる。ワーカーは実行中の処理(削除は 1 バッチ、要約は 1 件)を終えてから止まる(それぞれ最大 10 秒待つ)。途中だった削除結果は `running` のまま残り、次回の起動時の整理で `failed`(`indexer_restart`)になる。削除は期限(TTL)方式のため、遅れるだけで安全(arch 9.9)。プロセスの終了コードは、コンテナで PID 1 として動くときは、uvicorn が再送した SIGTERM が無視されるため **0** になる(`docker run --init` など PID 1 でなければ 143)。停止処理が走ったかは、ログで確認できる。

LLM の応答を待っている間に停止した場合は、次のとおり。

- 要約ワーカーは、並列の 1 本ごとに順に最大 10 秒待つ。要約の待ちは最大で 10 秒 × `SUMMARY_CONCURRENCY` で、並列数が 2 以上なら、削除ワーカーの待ちと合わせて停止猶予の 30 秒に達しうる(超えると SIGKILL される)
- 待ちの間に応答が届けば、成功は書き戻しを 1 回試み(`generated` になりうる)、失敗は再試行せず `pending` のまま残る。次の文書は処理しない
- 待ちを超えると LLM のクライアントを閉じて先へ進むが、**閉じても応答待ちは中断しない**。文書は `pending` のまま残り、次回の起動時の再走査で再開する(プロセス終了で応答待ちが打ち切られることは、コードからの推測で未確認)

ログは標準エラー出力に `日時 レベル ロガー名 メッセージ` の形式で出す。アクセスログはメソッド・ルートのテンプレート・ステータス・所要時間だけで、実際のパス(ID を含む)・本文・秘密値は出さない。

## 6. Crawler 向けの契約・確認事項

Crawler の実装時に、次を設計・実装と突き合わせる。**確認が要る事項に「確認」と付けた。**

Crawler の義務の要点(詳細は api 4.1・4.4):

- 開始通知・終了通知の再送は、最初と同じ内容で送る。違うと 409(`crawl_start_conflict` / `finish_content_mismatch`)になる
- 未知の `crawl_id` の終了通知にも 202 が返る。**202 は受理の確認ではない**
- 終了通知の受理は、Status API の `finish_received_at` などで確認する

### バッチ登録の失敗種別と Crawler の扱い(api 3.5・4.3)

| `failure_type` | 意味 | Crawler の扱い |
| --- | --- | --- |
| `oversize` | 原本が `MAX_RAW_BYTES` 超 | リトライしない |
| `document_rejected` | 文書固有の拒否 | 設計書どおり、上限付きでリトライしたあとスキップ(api 3.5 / arch 4.4)。連続 20 件でジョブ `failed` にする打ち切りは Crawler 側の規則で、Indexer は実装しない |
| `lock_not_owned` | ロックの所有確認に失敗 | スキップ・リトライせず、ジョブ `failed` |
| `write_conflict` | 書き込みの 409 の読み直しが `WRITE_CONFLICT_MAX_REREADS` を超えた(再試行可能) | 上限付きでリトライし、解消しなければジョブ `failed`・期限削除なし(スキップの対象にしない) |
| `update_conflict` | 変更なしの文書の `last_seen_at` の補完 Update が `retry_on_conflict` を超えて 409(再試行可能) | `write_conflict` と同じ |

ロックを途中で失ったバッチは、確認済みの文書の結果を返し、以降の未処理の文書はすべて `lock_not_owned` にして書かない(API-U-13 は設計上未決で、この案を採用)。

### リクエストの形と上限

- **バッチのサイズ防御**: `documents` が空、または `MAX_BATCH_DOCUMENTS` 超なら全体 400。`raw_content`(base64)は**デコードする前に**長さからサイズを判定する
  - 推定したデコード後サイズ(base64 の長さから算出)が `MAX_RAW_BYTES` 超なら、デコードせず文書単位の `oversize`(リトライしない)。合計には数えない
  - 申告された `size` だけが `MAX_RAW_BYTES` 超のときは、デコードしたあとドメインが `oversize` にする。この場合は合計に含まれる
  - デコードする文書の合計が `MAX_BATCH_BYTES` 超なら全体 400
  - ただし、base64 を含むリクエストボディが `MAX_REQUEST_BODY_BYTES` を超える原本は、`oversize` にならず**リクエスト全体が 400**(`Content-Length` を先に見る。チャンク転送では読んだ量で判定する。`Content-Length` が不正・極端に長い桁数でも 400)
  - `raw_content` は標準の base64(パディングあり・改行なし)。不正なら全体 400
- **`last-seen`**: `document_ids` が `MAX_LAST_SEEN_IDS`(既定 1,000)超なら全体 400。分割して送る
- **`content_hash`**: 小文字 64 桁の 16 進のみ受理する(大文字は全体 400)。Indexer は再計算も照合もしない(**確認**: Crawler の算出が小文字 hex か)
- **ID の文字と長さ**:
  - `source_id`・`crawl_id`・`lock.owner`・`lock.job_id`(パスの `source_id`・`crawl_id` を含む): 空・制御文字(0x00〜0x1f、0x7f。改行を含む)・256 バイト(UTF-8)超は 400。ログに偽の行を注入されないため
  - `external_id`: 空・4,096 バイト超・NUL は**リクエスト全体**の 400。改行・タブなどの制御文字は**許可**する(Linux のファイル名として正当で、1 件のために全体が恒久的に失敗しないように)
  - `last-seen` の `document_ids`、終了通知の `skipped_document_ids`・`oversize_document_ids` の要素: 小文字 64 桁の 16 進
  - 長さの上限は仮値(設計書に規定なし)。超える ID があると全体 400 になる
- **孤立サロゲート**(JSON の `\ud800` など。Linux で CP932 のファイル名を読むと生じうる): `external_id`・ID 類・`content_hash`・日時・`raw_content` に入ると**リクエスト全体**が 400 で、再送しても直らない(**確認**: Crawler が事前に除く・置き換える)。`title`・`mime_type`・`path`・`url` は文書単位の `document_rejected`
- **DELETE は `lock` を JSON ボディで運ぶ**: ソース削除 2・3 は `{"lock": {"owner", "job_id"}}` が必須(ボディなしは 400。チャンク転送も可)。ソース削除 1(`POST`)は `{"lock", "reason"?}`(`reason` は `source_deleted` のみ)を受け取るが、所有確認はしない。api 3.2 は運び方を決めていない(**確認**: Crawler の HTTP クライアントが DELETE にボディを載せられること)
- **`skipped_count`**(終了通知): 型(非負整数)だけを検証し、値は使わない。ID 一覧の件数との一致も検証しない
- `enumeration_completed` の終了通知では `enumerated_count` と 2 つの ID 一覧が必須。`failed`・`cancelled` では省略できる(`finished_at` は形式の検証のみ。保存も比較もしない)
- 型は strict: `ttl`・`min_delete_count` は整数、`ratio_threshold` は有限の数値、`force_delete`・`rewrite_mode` は真偽値(`1.5` や `"true"` は 400)。**意味上の範囲は検証しない**(型と int64 の範囲は検証するが、`ttl` の 0・負値、`ratio_threshold` の 1 以上・負値、`min_delete_count` の極端な値も通る。9 章の「しきい値・TTL・最小件数の誤設定」を参照)。日時はタイムゾーン付きの ISO 8601。`fetched_at`・`metadata` を含む未知の項目は無視する

### `document_id` の算出

`document_id` = SHA-256(`source_id` + NUL + `external_id`) の小文字 16 進。`external_id` はハッシュの前に NFC に正規化し、`\` を `/` に統一する(大文字小文字は区別する)。**先頭の `/` は除去しない**: 設計書の「ルートからの相対パス、先頭に `/` を付けない」は Crawler が渡す値の前提と読み、Indexer が除く規則とはしていない。`last-seen` は Crawler が算出した `document_id` を受けるため、**Crawler 側の算出と一致するか確認する**(api 4.3 の応答例の `document_id`(`src-docs` + `page-10023` など)、および `apps/indexer/tests/documents/test_document_id.py` の `API_EXAMPLE_VECTORS` で確認できる。共有のテストベクタは設計上未決(API-U-7))。

### 仮定義(Crawler・infra の設計の確定時に再確認)

設計書に定義がなく、Indexer が仮に置いたもの。変更箇所は `infrastructure/opensearch/jobs.py` と `common/locks.py`(ロック・フラグ)、`infrastructure/opensearch/connection.py`(索引名)に隔離してある。実 OpenSearch と食い違うと、テストが通っても実機で失敗しうる。

| 対象 | 仮定義 |
| --- | --- |
| ロック文書 | `loreley-jobs` の ID `lock-{source_id}`、項目 `owner`・`job_id`・`lease_expires_at`(ISO 8601)。所有 = `owner` と `job_id` が一致し、`lease_expires_at` が現在時刻より後。文書なし・期限切れ・不一致・形式不正はすべて「所有していない」 |
| メンテナンスフラグ | `loreley-jobs` の ID `maintenance`、項目 `enabled`(bool)。**fail-closed**: 文書があり `enabled` が真偽値の `false` と明示されているときだけ「立っていない」。それ以外(`"true"`・`1`・欠落・非 bool)は「立っている」とみなし、record_id と項目名だけを WARNING に出す。文書がなければ「立っていない」 |
| インデックス名 | `loreley-documents`(エイリアス想定)、`loreley-deletions`、`loreley-jobs`。環境変数で変更できる |
| マッピング | Indexer は作らない。`document_id` を keyword としてソートに使える、削除記録の `record_type`・`status`・`source_id` などが keyword、という前提 |
| `loreley-deletions` の文書 | `deletion-{source_id}`(現行世代)と `deletion_result-{crawl_id}`(削除結果)を同じインデックスに置く |
| 失敗種別・理由コードの名前 | `oversize`、削除結果の `reason`(`outcome_failed` / `outcome_cancelled` / `maintenance` / `indexer_restart` / `delete_error`、`count_mismatch` / `id_limit_exceeded` / `target_exceeds_denominator`)は仮名。`extract_failed` の種別(`unsupported_mime_type` など)は Indexer 内部の理由名で API には出ない(応答は `extract_failed: true` の真偽値のみ) |

## 7. 要約

- 既定は無効(`SUMMARY_ENABLED=false`)で、LLM を呼ばない。登録した文書は `summary_status=disabled` になる
- 有効にすると、OpenAI 互換の `POST {LLM_BASE_URL}/chat/completions` を呼ぶ(送るのは `model`・`messages`・`max_completion_tokens`。リダイレクトは追わない)。compose での接続先ごとの設定例は `deploy/compose/README.md` の「要約(LLM)」
- **外部送信**: 文書のタイトルと本文の先頭(下の `SUMMARY_INPUT_MAX_CHARS`)が接続先に送られる。設定は全データソース共通で、ソースや文書ごとの除外はできない。有効な間に登録された文書と、`pending` の文書はすべて送られる。送れない文書があるなら有効にしない。有効化は明示的に行う。外部の接続先には HTTPS を使い、HTTP は信頼できるローカル・閉域の環境だけにする(API キーと本文が暗号化されない)。環境変数のプロキシ設定(`HTTP_PROXY`・`HTTPS_PROXY`・`NO_PROXY` など)に従うので、プロキシ経由で通信することがある
- **料金**: 有料の接続先では、文書ごとの生成に料金がかかる。クライアントは 1 回だけ送り、再試行はワーカーが行う。直らない失敗は、再走査のたびに文書ごとに最大 `SUMMARY_MAX_ATTEMPTS` 回、繰り返し送る。打ち切り・拒否・タイムアウトなどは、そのつど課金されうる。止めるには、`SUMMARY_ENABLED=false` にして再起動する
- **出力の打ち切り**: 出力が `LLM_MAX_COMPLETION_TOKENS` に達して本文が空なら失敗にする(ログの理由は `the output was truncated by max_completion_tokens before any text`)。同じ課金が繰り返されるので、値を上げる。本文があれば、途中で切れていても採用する
- **失敗の扱い**: 接続失敗・タイムアウト・2xx 以外・不正な応答・2 MiB を超える応答・圧縮された応答(圧縮は受け付けない)は、文書を `pending` のまま残す。LLM クライアントがログに出すのは失敗の種別・HTTP ステータス・例外のクラス名・固定文と、2xx 以外の応答の `error_type`・`error_code`(LLM クライアントが持つ一覧 `KNOWN_ERROR_LABELS` の値だけ。それ以外は `-`)だけ(ワーカーは別に `document_id` を出す)。HTTP 429 は `error_code` でレート制限と残高不足を区別する(例 `credit_balance_exhausted` は残高不足で、追加するまで直らないが、再試行と再走査は続く)
- **モデル識別子**: `summary_model` には応答の `model` を保存する(なければ `LLM_MODEL`)
- 有効化後の既存の `disabled` 文書の一括生成は実装していない。要約を有効にした後や、モデル・接続先を変えて作り直したいときは、設定を変えて再起動してから、`rewrite_mode=true` でクロールして再登録する(arch 4.3・7.5)。対象ソースの全文書が再び送信され、課金される(指定方法は `deploy/compose/README.md`)
- 要約の入力は本文の**先頭 `SUMMARY_INPUT_MAX_CHARS`(既定 30,000)文字だけ**。仮値で、モデルを選定した後に見直す(arch U-9)
- 生成・書き戻しが `SUMMARY_MAX_ATTEMPTS` 回で直らない文書は `pending` のまま残り(`failed` へは遷移しない)、再走査で再び試す。再走査は起動時に即時に 1 回、以後は書き戻しの成功がない限り間隔を `SUMMARY_RESCAN_MIN_INTERVAL_SECONDS` から倍々で `SUMMARY_RESCAN_MAX_INTERVAL_SECONDS`(既定 1 時間)まで伸ばしながら続ける(成功でリセット)

## 8. メンテナンス(再インデックス・`rewrite_mode`)

手順の全体は arch 11 章(`_reindex`、切り替え前の確認、エイリアスの切り替え)。Indexer 側の要点は次のとおり。

- **開始前に、実行中の書き込みが終わったことを確認する**: 対象のソースに `running` のクロールがなく、`loreley-deletions` に待機中・判定中・実行中の削除結果がなく、要約生成も終わっていること。要約生成はジョブ記録を持たないため、確実な確認手段は Indexer の停止。終わらないときは Crawler と Indexer を止めてから始める(メンテナンスフラグは、すでに始まっている書き込みを止めない)
- **メンテナンスフラグ**(6 章の仮定義): Indexer は、削除の判定の前と削除の各バッチの前、要約の生成の前と書き込みの前に確認し、立っていれば書かない。待機中の削除は、順番が来た時点で立っていれば `failed`(理由 `maintenance`)になる。**登録と `last-seen` ではフラグを確認しない**(Crawler 側で止める前提)。フラグの書き込み方法(運用者の手動か Crawler の固定経路か)は設計書で未決(arch U-24)
- **メンテナンス解除後の要約の再開**: 要約の再走査の間隔が伸びているため、最悪で `SUMMARY_RESCAN_MAX_INTERVAL_SECONDS` 遅れる(新規登録分はキュー経由で遅れない)
- **`rewrite_mode=true` のクロールの前**: Indexer の要約生成を止めて終えておく(旧い設定で生成中の要約が、本文が同じため書き戻されうるので。arch 4.3)。止める確実な手段は Indexer の停止
- `_reindex` は要約も `_source` から引き継ぐので、再生成は不要

## 9. 既知の制限・運用上の注意

- **しきい値・TTL・最小件数の誤設定**: 開始通知のスナップショットの値の意味上の範囲を、Indexer は検証しない(設計書 arch 9.3・9.13(9) のとおり。検証は Admin API だけの設計)。Admin API を経由しない経路(Crawler の設定受付への直接入力、開始通知の直接呼び出し、`loreley-sources` の直接書き込み・復元など)で範囲外の値が入ると、次のようになる。Crawler 側と設定経路で範囲を守る
  - `ratio_threshold` は 0 以上 1 未満が正しい範囲。1 以上だと、T÷D が 1 を超えないため割合ルールが働かず、TTL が経過した対象の全件が削除されうる(強制削除と同じ結果。ただし列挙の完了・件数照合・各文書の TTL の再確認は働く)。負の値は、必ず「しきい値を超える」になり、削除されない側に倒れる(対象が `min_delete_count` 以下なら先に削除される)。欠損・NaN などの挙動は設計書でも未定義
  - `min_delete_count` が大きいと、小さなソースでは対象件数がそれ以下になり、割合ルールを素通りして削除される。負の値などの挙動は未定義
  - `ttl` が 0・負値・クロール時間より短いと、今回のクロールが見た文書も削除対象になりうる(特に `min_delete_count` 以下の小さなソースでは、割合ルールも素通りする)。`ttl` に追加の条件を入れていない(ユーザー判断。設計書 arch 9.8 の式のとおり)
- **判定時の `MalformedRecordError` が待ち行列の先頭を詰まらせる**: 待機中の削除結果の必須項目の欠落など、再試行しても直らない異常があると、その結果より後ろの全ソースの削除が止まる(削除しない側に倒れる。遅れるだけで安全)。外部からの改変かバグのときだけ起きる。**WARNING `deletion processing failed: crawl_id=... error=MalformedRecordError ...` を監視する**。不正な記録は一覧から除外され `running` のまま残る(record_id だけがログに出る)
- **判定フェーズの全体異常**(OpenSearch の障害など): 結果は `running` のまま、走査ごとにやり直す。待ちは `DELETION_POLL_INTERVAL_SECONDS` から倍々で `DELETION_POLL_BACKOFF_MAX_SECONDS` まで伸ばし、連続失敗の 1・2・4・8… 回目だけ WARNING を出す。連続失敗で `failed` にはしない(上限なし)
- **要約**: 7 章のとおり、先頭の一部だけを要約する・直らない失敗は繰り返し送る・メンテナンス解除後の再開が最悪で上限間隔遅れる
- **巨大な HTML の処理時間**: 小さな要素が大量にある 20 MiB 級の HTML は、抽出に約 40 秒かかる(同じ大きさのテキストは約 0.5 秒)。登録はソース単位のロックを握ったまま抽出するため、その間、同じソースの `last-seen` と登録が待たされ、Crawler のタイムアウトと再送が重なりうる(正しさには影響しない)
- **抽出**: 対応形式・対象外・安全上限・既知の制約は、この章の後半の「本文の抽出」
- **メンテナンスフラグの不正値は fail-closed**(6 章)。形式は Crawler 設計の確定時に再確認する。不正値のままだと削除と要約の書き戻しが止まり続ける
- **`ValueError`**: ドメインの形式不正以外の `ValueError`(バグなど)も 400 `invalid_request` になり、Crawler には「リクエスト不正」としか伝わらない。サーバ側の手がかりは WARNING `domain rejected the request: error=... origin=ファイル:行 関数名`
- **抽出失敗のログ**: 登録で抽出に失敗した文書は、WARNING `extraction failed: document_id=... reason=...` を出す(理由は API の応答と索引には出ない。失敗し続ける文書はクロールのたびに出る)。壊れた ZIP・XML などの想定できる破損は、理由 `corrupt_document` だけを出す。Office 文書の抽出で想定外の例外が出たときは、その直前に MIME タイプ・原本の大きさ・例外の型・トレースバックも WARNING で出す。例外の内容には、原本の一部が含まれうる
- **ログ**: `opensearch`・`opensearchpy`(`.trace`・`.helpers` を含む)・`urllib3`・`httpx2`・`httpcore2` のロガーは**ERROR 以上しか出ない**(ID を含む URL・本文を出さないため。`LOG_LEVEL=DEBUG` でも同じ)。ライブラリ由来の警告(接続の死活など)は出ない。500 のログは `error`・`error_type`・`origin` だけを出す。`crawl_id` は本文でも秘密でもないジョブ ID なので、`crawl_runs` のログ(削除の完了・失敗、未知の `crawl_id` の終了通知など)には出る。API 層のログには ID を出さない
- **404 の応答が JSON の配列・文字列・`null` のとき**(`Content-Type: application/json`): opensearch-py が想定外の例外(`AttributeError`)を送出し、通常の失敗の経路(`TransportError`)を外れる。API では 500 `internal_error` になる(ログは `origin` だけで、本文・ID は出ない)。OpenSearch 本体はこの形を返さないが、プロキシ・誤設定のエンドポイントが返しうる。実機確認(U-31)の対象
- **同一の `crawl_id`** を別の `source_id` で同時に開始通知すると、結果の作成が競合しうる(`crawl_id` はジョブ ID で一意という前提。単一 Crawler の MVP では起きない)

### 本文の抽出

#### 対応する形式

| 形式 | 受け付ける MIME | 本文になるもの |
| --- | --- | --- |
| テキスト・Markdown | `text/plain`・`text/markdown`・`text/x-markdown` | 原文 |
| HTML | `text/html` | script・style を除くテキスト |
| PDF | `application/pdf` | 全ページのテキスト |
| Word(`.docx`) | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | 段落と表(文書順)。テキストボックスは、含む段落の後に出す |
| Excel(`.xlsx`) | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | シート名と、行ごとのセルの値。数式は保存されている計算結果(保存がなければ空) |
| PowerPoint(`.pptx`) | `application/vnd.openxmlformats-officedocument.presentationml.presentation` | スライドの表示順の、図形・グループ・表のテキスト |
| CSV・TSV | `text/csv`・`text/tab-separated-values` | 行ごとの欄の値 |

- MIME は Crawler が決める。Indexer は中身から形式を推定せず、別名(`application/csv` など)も受け付けない。`mime_type` と中身が違えば `extract_failed`
- 表の行は 1 行にし、セルをタブで区切る。行末の空のセルと、空の行・段落は出さない。Excel のシートの間と PowerPoint のスライドの間には空行を入れる
- Excel の日付・時刻は `YYYY-MM-DD`・`YYYY-MM-DD HH:MM:SS`・`HH:MM:SS`、期間は `H:MM:SS`。表示の書式(%・通貨・桁区切り)は再現しない(15% は `0.15`)
- 非表示のもの(Word の隠し文字、Excel の非表示のシート・行・列、PowerPoint の非表示のスライド)も本文になる
- CSV の引用符の閉じ忘れなどで、1 つの欄が 131,072 文字を超えるときは、復号した文字列の全体をそのまま本文にする

#### 対象外(本文にならないもの)

- Office 文書の、ヘッダー・フッター(PowerPoint のスライド番号・日付を含む)、脚注・文末脚注、コメント、発表者ノート、変更履歴の削除分、ルビの読み、マクロ、埋め込みファイル、画像、グラフ・SmartArt の文字、段落の自動番号、ハイパーリンクの URL
- 旧形式(`.doc`・`.xls`・`.ppt`)、画像・スキャン PDF の OCR

#### 文字コード

- テキスト系(CSV・TSV を含む)は、UTF-8(BOM 可)の厳密デコード → CP932 の厳密デコードのみ。どちらも失敗すれば `extract_failed`(EUC-JP などの誤判定は完全には防げず、文字化けした本文として登録されうる)
- **UTF-16・UTF-32 の CSV・TSV**(Excel の「Unicode テキスト」など)は、File System Connector のソースでは `extract_failed` になる。Web Connector のソースでは、Crawler が UTF-8 に変換して送るので読める。File System で取り込むには、UTF-8 か Shift_JIS(CP932)で保存し直す
- 日本語 PDF の抽出品質は未検証

#### 失敗と打ち切り

- 破損、暗号化(パスワードつき)、下の安全上限の超過は `index_status=extract_failed` にし(タイトルとメタデータは登録される)、同じバッチのほかの文書は処理を続ける
- 必須の要素がない文書(Word の本文の `w:body`、Excel のブックのシートの一覧とシートの `sheetData`、PowerPoint のスライドの図形の並びなど)は破損として扱い、空の本文で成功にはしない。スライドが 1 枚もない PowerPoint は、空の本文で成功する
- 過去に `extract_failed` で登録された文書は、次のクロールで毎回再抽出される。追加の操作なしで本文が入る
- 本文が `MAX_CONTENT_BYTES` を超えたら、残りを読まずに切り詰めて `truncated=true` にする。Excel は、走査量の上限に達したときも、途中までを `truncated=true` で登録する

#### 安全上限(コードの定数。環境変数では変えられない)

| 対象 | 上限 |
| --- | --- |
| ZIP の項目数 | 10,000 |
| 木に展開する 1 部品(docx・pptx の部品、関係の部品、Excel のブック) | 32 MiB、かつ `<` と属性の数の合計が 4,000,000 |
| 逐次に読む 1 部品(Excel のシート・スタイル・共有文字列) | 128 MiB(共有文字列は 64 MiB) |
| 1 文書で読む合計 | docx・pptx は 64 MiB、xlsx は 128 MiB |
| Excel の走査量(スタイル・共有文字列・全シートの要素数) | 5,000,000 |
| XML の名前空間の宣言の値 | 128 バイト |
| すべての XML の部品の、`<` から次の `<` まで(開始タグと後ろの文字) | 1 MiB |
| 関係(rels)を持つ部品の名前 | 256 文字 |

- 画像などの読まない部品は、大きさの上限に数えない
- DTD を持つ部品、UTF-8 以外の XML の部品、名前空間の宣言や部品の名前が上限より長いものは、破損として扱う。外部参照はたどらず、マクロは実行しない
- 属性の数は、`=` の後(空白を挟んでもよい)に引用符が続く箇所で数える。本文の文字の同じ並びも数に入る
- Word で 32 MiB 近い本文の部品を合成した場合、`<` と属性の合計は約 270〜290 万だった(実際の Word のファイルでは測っていない)。短いセルや短い文字列が多い Word・PowerPoint の文書は密度が高く、25 MiB 前後で上限に当たって `extract_failed` になりうる(ライブラリで作った文書の密度からの換算)
- 1 か所に 1 MiB を超える文字を書いた文書(ほかのツールが 1 つの段落やセルに長い文字列を入れたものなど)は `extract_failed` になる
- 値の根拠と読み方は arch 4.5.7。定数は `documents/extraction/office/package.py`

#### 既存のデータソースへの影響

- **対応形式が増えるので、既存のデータソースでも、次のクロールから上の形式の文書が取り込まれ、処理時間が増える**。要約が有効なら、足した形式の本文も LLM に送られる(7 章)。取り込みたくないものは、データソースの除外の設定(`exclude_patterns` など)で除く
- Office が開いているファイルの横に作る一時ファイル(`~$報告書.docx` など)は、中身が Office 文書ではないので `extract_failed` として並ぶ。除くには、File System のソースの `exclude_patterns` に `**/~$*` を足す

#### 処理時間とメモリの実測

開発用 Mac の Docker(Linux コンテナ、CPU 3・メモリ約 6.8 GiB、Python 3.12.16、lxml 6.2.1)で、合成した原本を 1 件ずつ測った値(本文の上限は既定の 5 MiB。最大メモリはプロセス全体の常駐で、起動分の約 50〜70 MiB を含む)。保証値ではない。Word・Excel・PowerPoint で保存した実ファイルでは測っていない。

| 原本 | 時間 | 最大メモリ |
| --- | --- | --- |
| xlsx: 数値 20 列 × 13 万行(15.6 MiB) | 約 12 秒 | 228 MiB |
| xlsx: 共有文字列 80 万件(15.5 MiB) | 約 9 秒 | 186 MiB |
| xlsx: 日付だけの 40 万行(3.8 MiB) | 約 6 秒 | 106 MiB |
| xlsx: 書式だけの空セル 500 万個(9.5 MiB。走査量の上限で打ち切り) | 約 23 秒 | 271 MiB |
| docx: 日本語の段落(15.6 MiB) | 約 1 秒 | 190 MiB |
| pptx: 1,000 スライド(2.1 MiB) | 約 1 秒 | 79 MiB |
| CSV: 値のある 20 MiB 級 | 約 1〜4 秒 | 260 MiB 以下 |
| CSV: 区切りだけの 20 MiB | 約 12〜13 秒 | 355 MiB |
| 細工した xlsx(原本 10 MiB 未満) | 長いもので約 30 秒 | 約 1.0 GiB(上限近くのブックの部品を持つもの)。シートの定義や関係を大量に並べたものは約 1.4 GiB(縮小した規模からの外挿) |
| 細工した docx・pptx(原本 10 MiB 未満) | 長いもので約 21 秒 | 約 1.2 GiB(名前がすべて異なる属性や要素を詰めたもの) |

**1 バッチの実測**: 同じ環境で OpenSearch とともに起動し、Crawler の既定の上限(20 件・原本 32 MiB)以内のバッチを登録 API に送って、応答までの時間(索引への書き込みを含む)と Indexer のプロセスの最大の常駐を測った値。要約は無効。

| 1 バッチの内容(原本の合計) | 時間 | 最大メモリ |
| --- | --- | --- |
| xlsx: 書式だけの空セル × 3 件(28.5 MiB) | 約 73 秒 | 413 MiB |
| xlsx: 日付だけの 40 万行 × 8 件(30.5 MiB) | 約 71 秒 | 354 MiB |
| xlsx: 数値 20 列 × 13 万行 × 2 件(31.2 MiB) | 約 31 秒 | 388 MiB |
| docx: 短い段落 × 20 件(20.4 MiB) | 約 136 秒 | 402 MiB |
| docx: Word 相当の書式の 31 MiB の部品 × 20 件(14.9 MiB) | 約 61〜63 秒 | 631 MiB |
| CSV: 区切りの多い 20 MiB と 11 MiB(31.0 MiB) | 約 22 秒 | 264 MiB |
| 細工: 30 秒かかる xlsx × 20 件(3.0 MiB) | **約 632 秒** | 220 MiB |
| 細工: 木の部品が上限近くの docx・xlsx・pptx × 20 件(20.3 MiB。3 回続けて送る) | 約 139〜143 秒 | 約 1.4 GiB |

処理の後も常駐メモリは戻らないことがある(上の最後の例で 1.1〜1.3 GiB)が、同じプロセスで続けて処理しても最大は増えなかった。

#### 既知の制約と残るリスク

- **1 バッチの抽出が、登録の応答待ち(Crawler の既定 300 秒)を超えうる**: 通常の内容の文書のバッチは、上の実測では長いもので約 140 秒だった。一方、1 件に 20〜30 秒かかる細工した小さなファイルや、空のセルばかりの xlsx が 1 バッチに多数並ぶと超える(20 件で約 632 秒)。**超える組み合わせは、次のクロールでも同じように失敗し、自然には直らない**(抽出の結果を持ち越さず、毎回抽出するため)。そのソースのジョブは `failed` を繰り返すので、原因のファイルを、データソースの除外の設定(`exclude_patterns` など)で除く。ファイルを除けないときは、Crawler の `LORELEY_CRAWLER_BATCH_MAX_DOCUMENTS`(既定 20)を減らすか、`LORELEY_CRAWLER_INDEXER_REGISTER_BATCH_TIMEOUT_SECONDS`(既定 300)を延ばす(`deploy/compose/compose.yaml` はこの 2 つを渡していないので、`crawler` の `environment` に足す)
- **細工した Office 文書は、大きなメモリを使いうる**: 木に展開する部品(3 形式とも)を `<` と属性の上限の近くまで詰めると、1 件で約 1.0〜1.2 GiB、1 バッチの処理中は約 1.4 GiB になった(上の実測)。Indexer のコンテナにメモリの上限を設けるときは、これを見込む。時間と合わせて、文書単位のリソースの制限(別プロセスでの抽出など)は持たない
- 抽出の時間による打ち切りはない(結果が負荷で変わらないようにするため)。抽出中はソース単位のロックを握ったままになる
- Python 3.12 の古いパッチ版では、結合文字が大量に並ぶ本文の正規化(NFC)に、長さの 2 乗の時間がかかる(開発機の 3.12.11 で 8 万文字に約 3 秒。コンテナの 3.12.16 では起きない)。ローカル実行では Python を更新する

## 10. テスト方針

単体テストのみ(`uv run pytest`)。

- OpenSearch アクセス層と LLM は**インメモリの fake** に差し替える(`tests/fakes/`)。fake は `_seq_no` の楽観ロック、refresh による可視性、`delete_by_query` の競合を模擬し、409 の再現や割り込みのフック、応答の差し替え、実行ゲートを備える。時計は固定
- OpenSearch の実クライアント(opensearch-py)を通る経路(ログへの漏洩、404 の本文の形の分類、接続エラー)は、**127.0.0.1 のローカル HTTP スタブ**で確認する(`tests/infrastructure/opensearch/`)
- LLM のクライアントは、**127.0.0.1 のローカル HTTP スタブ**で確認する(`tests/infrastructure/llm/`)。外部の API と実キーは使わない
- 競合・順序の問題は、実際の同時実行に頼らず、フック・ゲート・直列キュー制御で決定的に再現する(arch 16.1)。起動順・ログ・API は FastAPI の `TestClient` で確認する
- ログへの本文・秘密情報の漏洩(R9)は、センチネル文字列を使って全ロガーの出力を検査する(起動時の設定エラーは、`python -m loreley_indexer.main` を子プロセスで起動して標準エラー出力も検査する)。依存ルール(module の R1〜R9)は import を AST で検査する(R6〜R8 は部分検査)
- **fake の限界**: fake は設計書の理解を再現したもので、実 OpenSearch と食い違うことがある。U-31 の一部(painless の Update、日時の正規化と date 型での受理、`update` の 404 の本文、ソース削除の `delete_by_query` と実行前 refresh、`search_after` と `document_id` のソート)は結合テスト(OpenSearch 2.19.7 と 3.9.0、`tests/integration/indexer/`)で実機確認した(結果は `docs/v0.x/test-results/indexer-integration.md`)。次は実機でしか確認できず、**未実施(U-31)**: 競合(409)時の `_seq_no` による楽観ロックの動作と存在しない文書への `if_seq_no` 付き操作の応答(基本の `if_seq_no` 条件付き操作は確認済み)、`delete_by_query` の再実行の上限の数値(K48)、`delete_by_query` の競合と `version_conflicts`・タイムアウトの再送抑止、`retry_on_conflict`、`_reindex`、シャードの部分失敗の応答形(refresh・検索・件数)、404 の本文の形のうち `result:not_found` と、`update` 系・書き込み系の `index_not_found_exception`(`update` の `document_missing_exception` と `found:false` は確認済み。Status API の GET での `index_not_found_exception` は手動で再現して観測した。結果は `docs/v0.x/test-results/indexer-integration.md`)。なお「`Instant` で比較しているか」までは、結合テストでは判別できない(Indexer が固定幅 UTC・ミリ秒へ正規化してから比較するため、文字列比較と同値)。LLM は OpenAI(`gpt-6-luna`)との接続だけを確認した(短いサンプル 3 件。Ollama・Claude と長い文書は未確認)。実 Crawler との接続、実 uvicorn 経由の接続切断も未確認
- Dockerfile は、ビルドと同じ手順(`uv sync --locked --no-dev --no-install-project`、起動、`/healthz`、SIGTERM)をローカルで再現して確認した。`docker build apps/indexer` は成功し、イメージの非 root での実行・依存(dev 依存と `uv` を含まない)・`HEALTHCHECK` の定義・URL 未設定での起動エラー(秘密値が出ない)を確認した。ベースイメージ(Python 3.12.16)のコンテナ内で全テストが通ることも確認した。OpenSearch に接続しての実コンテナの起動は、compose(`deploy/compose/`、OpenSearch 2.19.7 と 3.9.0)で確認した(結果は `docs/v0.x/test-results/indexer-integration.md`)
