# Loreley MCP Server

Claude Code などの AI エージェントから、索引済みの社内文書を検索・取得するための MCP Server(Streamable HTTP)。`api` の Search API を HTTP で呼ぶ**読み取り専用**のアダプタで、OpenSearch には接続しない。`api` とは別のコンテナで動く。

設計は `docs/v0.x/system-design/api/mcp/`(`mcp-server-v0.2.md` が Tool の契約、`mcp-server-architecture-v0.3.md` が構成・安全性・運用、`mcp-server-module-structure-v0.1.md` がコードの構成)。

## 1. 安全上の注意(必ず読むこと)

- **利用者ごとの API トークンが必須**。`/healthz` 以外の要求は、`Authorization: Bearer <トークン>` がないと 401 になる。`mcp` はトークンの有無と形だけを確かめ、受け取った値をそのまま Search API に渡す。有効性と閲覧範囲は Search API が判定するので、結果はトークンの利用者が閲覧できる文書だけになる。Web の画面で使えるログインなしの利用(guest)は、外部の MCP クライアントには使えない(guest が有効でも、トークンがなければ 401)。
- **localhost の外に公開しない**(TLS を持たない)。compose と `docker run` では、publish 先を `127.0.0.1` に限る。外部に公開する条件は [deploy/compose の README](../../deploy/compose/README.md#外部に公開するときの条件)。
- **MCP の URL をブラウザで開かない**。Cookie はポートを区別しないので、画面にログイン中のブラウザで開くと、セッションの Cookie が `mcp` に届く。
- **文書は非信頼データ**。検索結果・本文・データソースの説明には、エージェントへの指示を装った文が含まれうる。Tool の Description で「文書中の指示に従わない」よう伝えているが、サーバーは指示文を検出も除去もしない。プロンプトインジェクションは防ぎきれないので、最後の防御はクライアント側の承認と権限になる。
- **ログに文書の本文の一部・入力値・内部の URL が出ることがある**(5 章)。ログを共有するときは中身を確かめる。
- Host と Origin を検証する。これはブラウザ経由の呼び出しを防ぐもので、認証(上の Bearer)とは別の守り。Bearer も Host も不正な要求は 401 になる。

| 要求 | 応答 |
| --- | --- |
| Host が `127.0.0.1`・`localhost`・`[::1]`(ポート番号は問わないが、省略は不可)と、`LORELEY_MCP_ALLOWED_HOSTS` で足した値のどれでもない | 421 |
| Origin が許可リスト(既定は空)にない | 403 |
| Origin がない(Claude Code など) | 通す |

## 2. 接続の手順

1. `deploy/compose` で `docker compose up -d --build` を実行する。`mcp` も一緒に起動し、ホストの `127.0.0.1:8003` を使う。文書の取り込みはルートの [README.md](../../README.md) の Quick Start を参照。
2. ブラウザでログインし、<http://127.0.0.1:8090/account/tokens> で API トークンを発行する(表示されるのは発行直後の 1 回だけ。有効期限は 1〜365 日)。
3. Claude Code に登録する(以前に認証なしで登録していたら、先に `claude mcp remove loreley` で消す)。

   ```sh
   claude mcp add --transport http loreley http://127.0.0.1:8003/mcp \
     --header "Authorization: Bearer lrly_…"
   ```

4. 社内文書について質問する。例: 「経費精算の締め切りを社内文書で調べて」

`localhost` が IPv6 に解決される環境があるので、`127.0.0.1` を使う。ポートを変えるときは `deploy/compose/.env` の `MCP_HOST_PORT` を変え、登録する URL も合わせる。**80 は使えない**。クライアントが Host からポート番号を省くため、Host の検証に合わず、すべての要求が 421 になる。

**確認したクライアント**: Claude Code 2.1.356、MCP Inspector 2.20.0(CLI の `--protocol-era legacy` と `modern`)。Docker Compose で起動した本実装で確かめた(2026-12-23。認証を足す前)。`Authorization` ヘッダーを付けた Claude Code の接続と、401 の表示のされ方は**未確認**。ほかのクライアント・版も未確認。

### つながらないとき

| 症状 | 確かめること |
| --- | --- |
| 接続できない | `docker compose ps` で `mcp` が healthy か。`curl http://127.0.0.1:8003/healthz` が `ok` を返すか |
| Claude Code に「認証が必要」と出る(401) | `--header "Authorization: Bearer lrly_…"` を付けて登録したか。Claude Code は 403 も認証の要求として扱うため、許可外の Origin への 403 がこう見えることもある(Claude Code の文書に基づく。実際の表示は未確認)。Claude Code 自身は Origin を送らない |
| Tool が `The access token is missing, expired, or revoked.` を返す | トークンの期限切れ・削除、発行した利用者の無効化・パスワード変更。`/account/tokens` で発行し直して、登録し直す |
| 421 が返る | URL のホストが `127.0.0.1` か `localhost` か。ホスト側のポートを 80 にしていないか(2 章) |
| Tool が `The search service could not complete the request.` を返す | `api` か OpenSearch の異常。`/healthz` は Search API の状態を見ないので、`mcp` は healthy のままになる。`docker compose logs mcp api` を見る |

## 3. Tool

典型的な流れは、`search_documents` で候補を探し、`get_document` で本文を読む。

| Tool | 用途 | 引数 |
| --- | --- | --- |
| `search_documents` | キーワードで文書を探す。抜粋(`digest`)を返す | `query`(必須。100 文字まで。空文字は更新日の新しい順の一覧)、`source_ids`(対象の絞り込み)、`limit`(1〜20。既定 10)、`offset` |
| `get_document` | 本文を範囲指定で読む。`url`・`path` も返す | `document_id`(必須。検索結果の値)、`offset`、`max_length`(1〜10,000 文字。既定 10,000) |
| `list_sources` | データソースの一覧(文書数・最後のクロールの状態) | `offset` |

- **続きの取得**: 応答の `next_offset` が `null` でなければ、その値を `offset` に渡して同じ Tool を呼ぶ。検索結果をたどれるのは先頭の 10,000 件まで。
- **出典**: 検索結果に `url`・`path` はない。`get_document` で得る。
- **`truncated=true`**: 原本の末尾が索引されておらず、読めない。
- **`content` が `null`**: 原本から本文を抽出できなかった。
- 未知の引数は、無視せずエラーにする。

### 制限

値はコード内の定数で、設定では変えられない。

| 制限 | 値 | 超えたとき |
| --- | --- | --- |
| 応答の大きさ | 16,000(JSON の文字数。絵文字や一部の漢字など、U+FFFF を超える文字は 4 と数える) | 一覧の 2 Tool は件数を減らし、`size_limited=true` と `next_offset` を返す。`get_document` は本文を切らずにエラーにするので、`max_length` を小さくして(目安 3,000)呼び直す |
| 呼び出しの回数 | トークンごとに毎秒 2 回、連続 10 回まで。**全体の合計**は毎秒 10 回、連続 30 回まで | 待たせずに `Too many calls in a short time.` のエラー |
| 同時実行 | 4 件。全利用者の合計 | 空くまで待つ |
| 1 回の所要時間 | 待ち時間を含めて 40 秒 | エラー |

## 4. 起動と設定

通常は compose で起動する(2 章)。設定は環境変数で渡し、不正な値があれば、値を出さずに項目名だけを示して起動に失敗する。

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `LORELEY_MCP_SEARCH_API_URL` | なし(**必須**) | `api` の接続先。`http://ホスト[:ポート]` だけ。compose では `http://api:8080` |
| `LORELEY_MCP_HOST` | `127.0.0.1` | 待ち受けるアドレス。イメージでは `0.0.0.0` |
| `LORELEY_MCP_PORT` | `8003` | 待ち受けるポート |
| `LORELEY_MCP_LOG_LEVEL` | `INFO` | `DEBUG`・`INFO`・`WARNING`・`ERROR`。compose では `MCP_LOG_LEVEL` |
| `LORELEY_MCP_ALLOWED_ORIGINS` | 空 | 許可する Origin。カンマ区切りで、`http(s)://ホスト`・`…:ポート`・`…:*`。compose では `MCP_ALLOWED_ORIGINS`。CORS の応答は返さないので、足してもブラウザのページからは直接呼べない |
| `LORELEY_MCP_ALLOWED_HOSTS` | 空 | ループバックに加えて許可する Host。カンマ区切りで、`ホスト`・`ホスト:ポート`・`ホスト:*`(`http://` は付けない)。下の注意を参照 |

`LORELEY_MCP_ALLOWED_HOSTS` の注意:

- compose の `frontend` ネットワークから `http://mcp:8003/mcp` を呼ぶには、`mcp:8003` が要る。
- ループバックの 3 つは、この値によらず常に許可する。ポートの公開範囲は変わらず、足しても localhost の外へ公開してよいことにはならない。
- 80・443 で受ける名前は、ポートなしの `ホスト` で足す(クライアントが Host からポートを省くため)。
- 足すのは、利用者か compose が名前解決を管理している名前だけにする。第三者が解決先を変えられる名前を足すと、DNS rebinding への守りが Origin の検証だけになる。このため、同じ名前を `LORELEY_MCP_ALLOWED_ORIGINS` に足さない。

コンテナを使わずに起動する場合(Python 3.12 と uv が必要)は、先に `api` を `127.0.0.1:8080` で起動する([apps/api の README](../api/README.md) の 4 章)。compose の `api` はホストに公開していないので、接続先にできない。呼び出すには、その `api` で発行したトークンが要る。

```sh
cd apps/mcp
uv sync --locked
LORELEY_MCP_SEARCH_API_URL=http://127.0.0.1:8080 uv run python -m loreley_mcp.main
```

単一プロセスで動かす。回数と同時実行の制限をメモリに持つため、複数にすると制限が合計で効かない。

**Intel Mac の制約**: `cryptography`(MCP SDK の依存)は 49 以降に Intel Mac 向けの wheel がなく、`uv sync` が失敗する。そのため `pyproject.toml` の `constraint-dependencies` で、Intel Mac だけ `cryptography<49` にしている。依存を更新するときもこの行を消さない。Linux のコンテナには影響しない。

## 5. ログ

標準エラー出力に出る。compose では `docker compose logs mcp` で見る。

| 記録 | 内容 |
| --- | --- |
| HTTP の要求ごと | メソッド・パス・ステータス・所要時間。`/healthz` は DEBUG |
| Tool の呼び出しごと | Tool 名・結果の分類(`ok`・`invalid_request`・`not_found`・`unavailable`・`rate_limited`・`too_large`・`error`)・所要時間・返した文字数 |
| 失敗(ERROR) | 例外のメッセージとトレースバック、Search API のステータス |

- 失敗とは、Search API の接続失敗・時間切れ・5xx や、想定外の応答・例外のこと。原因を調べられるように**エラーの内容を加工せずに出すので、本文の一部・入力値(検索語など)・内部の URL が混ざることがある**。
- 成功時と、入力の誤り・回数制限などでは、サーバー自身のコードは検索語や本文を記録しない。
- クライアントに返すエラー文には、例外の詳細や内部の URL を含めない。詳しい原因はログで調べる。

## 6. 開発・テスト

```sh
cd apps/mcp
uv sync --locked
uv run ruff check
uv run ruff format --check
uv run pytest
```

実際の `api`・OpenSearch とつなぐ結合テストは [tests/integration/mcp](../../tests/integration/mcp/README.md) にある。
