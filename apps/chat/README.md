# Loreley Chat API

社内文書についての質問に、出典つきで回答する API。LLM(Responses API)が検索と本文の取得を選び、`mcp` の Tool を使って調べる。会話も文書も保存せず、OpenSearch と Search API には直接接続しない。

設計は `docs/v0.x/system-design/api/chat/`(`chat-api-v0.1.md` が契約、`chat-api-architecture-v0.1.md` が処理方式・安全性・運用、`chat-api-module-structure-v0.1.md` がコードの構成)。それぞれの `v0.2` は追補で、v0.1 と組で読む。

## 1. 安全上の注意(必ず読むこと)

- **ログインか guest が必要**。`web`(Nginx)が、ブラウザの Cookie(なければ guest)を `api` の代理トークンに差し替え、`Authorization` に付けて渡す。`chat` は `/healthz` 以外で、LLM と `mcp` を使う前に、このトークンを `api`(`GET /internal/auth/v1/delegated-credential`)に確かめ、同じ値で `mcp` を呼ぶ。Cookie は見ず、API トークンは受けない。guest と Chat を有効にすると、画面を開ける人は誰でも LLM の料金を発生させられる。コンテナはホストに publish せず、`web`(Nginx)だけから呼ぶ。Host と Origin の検証は、ほかのサイトのページからの呼び出しを防ぐもの。
- **`chat` と `mcp` を通るのは、検索にだけ使える代理トークン**(60 分)。回答に使う文書は、質問した利用者の閲覧範囲の中だけ。`chat` か `mcp` が侵害されると、質問・回答と、その範囲の文書を読まれうるが、代理トークンでは管理の API は使えない(ブラウザで `mcp` の URL を開くと Cookie が `mcp` に届くので、開かない)。
- **localhost の外に公開しない**(TLS を持たない)。条件は [deploy/compose の README](../../deploy/compose/README.md#外部に公開するときの条件)。
- **有効にすると、質問、会話、LLM が読んだ文書の内容が、設定した接続先に送られる**。どの文書が送られるかは LLM の選択で決まる。`store: false` を指定するが、提供者が何も保持しないという意味ではない(OpenAI は不正利用の監視のログを最大 30 日保持する)。
- **費用は抑えない**。上限は 1 質問あたりの LLM の呼び出し回数だけで、同時の質問数や総額は制限しない。提供者側の利用上限を設定する。
- 文書内の指示に LLM が従う可能性と、誤った回答をする可能性は、防ぎきれない。出典を開いて確かめる。
- API キーは応答とログに出さないが、`docker inspect` などでコンテナの環境変数として見える。
- 異常のときのログには、原因を調べるために、質問や文書の一部が混ざることがある。

## 2. 設定

環境変数で渡し、不正な値があれば、値を出さずに項目名だけを示して起動に失敗する。`LORELEY_CHAT_ENABLED` が `false` の間は、`LLM_` の項目の値を検証せず(呼び出し回数の型と範囲を除く)、LLM に接続しない。

| 環境変数 | 既定 | 説明 |
| --- | --- | --- |
| `LORELEY_CHAT_MCP_URL` | なし(**必須**) | `mcp` の接続先。`http://ホスト[:ポート]/パス`。ホストがループバックでなければ、要求の `Host` になる値を `mcp` の `LORELEY_MCP_ALLOWED_HOSTS` に入れる(`ホスト:ポート` か `ホスト:*`。80 番は `ホスト` だけ) |
| `LORELEY_CHAT_AUTH_API_URL` | なし(**必須**) | 代理トークンを確かめる `api` の接続先。`http://ホスト[:ポート]` だけ。compose では `http://api:8080` |
| `LORELEY_CHAT_PUBLIC_ORIGIN` | 空(ローカル構成) | 利用者がブラウザで開く Origin(`https://ホスト[:ポート]`)。`api` の `LORELEY_API_PUBLIC_ORIGIN` と同じ値にする。compose では `LORELEY_PUBLIC_ORIGIN`。設定すると Host の検査をやめ、回答の要求の Origin をこの値と比べる |
| `LORELEY_CHAT_ENABLED` | `false` | Chat の有効化 |
| `LORELEY_CHAT_LLM_BASE_URL` | 空 | Responses API に対応した接続先(`/v1` まで)。有効なら必須 |
| `LORELEY_CHAT_LLM_API_KEY` | 空 | API キー。認証が不要な接続先では空 |
| `LORELEY_CHAT_LLM_MODEL` | 空 | モデル名。有効なら必須 |
| `LORELEY_CHAT_LLM_REASONING_EFFORT` | 空(送らない) | 推論の強さ。値は検査せずに送る |
| `LORELEY_CHAT_LLM_MAX_CALLS` | `20` | 1 質問あたりの LLM の呼び出し回数の上限(3〜100) |
| `LORELEY_CHAT_HOST` | `127.0.0.1` | 待ち受けるアドレス。イメージでは `0.0.0.0` |
| `LORELEY_CHAT_PORT` | `8004` | 待ち受けるポート |
| `LORELEY_CHAT_LOG_LEVEL` | `INFO` | `DEBUG`・`INFO`・`WARNING`・`ERROR` |

Indexer の要約の設定(`LORELEY_INDEXER_LLM_*`)は読まない。起動時に LLM へ接続して確かめないので、誤ったキーは最初の質問で失敗する。

動作を保証する接続先は OpenAI だけ。OpenAI は `gpt-6-luna` で回答と出典を確認した(2026-12-26。架空の短い文書 4 件)。Responses API に対応した別のサーバーは指定できるが未確認で、Chat Completions だけのサーバーは使えない。

## 3. API

契約は `chat-api-v0.1.md` と `chat-api-v0.2.md`。`POST /api/chat/v1/answers`(回答を SSE 形式で返す)、`GET /api/chat/v1/status`(有効かと送り先)、`GET /healthz`(何にも接続しない死活確認)。

回答と状態の要求は、Host・Origin → 認証 → 有効か → 要求の形の順に調べる。代理トークンがない・使えない(guest が無効なときの未ログインを含む)なら 401 `unauthenticated`、初回のパスワード変更が済んでいなければ 403 `password_change_required`、`api` に確かめられなければ 503 `unavailable`。`web` を通すと、`api` が止まっている間は、`chat` に届く前に Nginx が同じ形の 503 を返す。

`POST /api/chat/v1/answers` の任意の項目 `source_ids` で、検索・取得の対象をデータソースに限定できる。

- 1〜50 件(重複を含めて数える)。各要素の形式は Search API の `source_ids` と同じ。
- 絞り込まないときは項目を省略する。`[]` と `null` は 400 になる。
- 存在しない ID はエラーにならず、0 件になる。全データソースには広がらない。
- その要求だけに効く。後続の質問にも使うときは、毎回指定する。
- LLM が Tool の引数を変えても、範囲の外の文書は LLM にも出典にも渡さない。ただし、アクセス制御ではない。`history` の内容がどの範囲で作られたかは検査しない。

## 4. 起動

compose では `chat` サービスとして起動する(無効でも起動する)。有効化の手順は [deploy/compose の README](../../deploy/compose/README.md#chat)。画面(Chat View)は `web` が `/chat/` で配信する([apps/web](../web/README.md))。

コンテナを使わずに起動する場合(Python 3.12 と uv が必要)は、先に `api`([apps/api の README](../api/README.md) の 4 章)と `mcp`([apps/mcp の README](../mcp/README.md) の 4 章)を起動する。

```sh
cd apps/chat
uv sync --locked
LORELEY_CHAT_MCP_URL=http://127.0.0.1:8003/mcp \
LORELEY_CHAT_AUTH_API_URL=http://127.0.0.1:8080 \
  uv run python -m loreley_chat.main
```

`web` を通さずに直接呼ぶと、代理トークンが付かないので 401 になる。試すときは、`api` の `GET /internal/auth/v1/chat-credential` に Cookie を送り(guest なら不要)、応答ヘッダー `X-Loreley-Chat-Authorization` の値を `Authorization` に付ける。回答の要求には、`Origin: http://127.0.0.1:8004`(呼び先と同じ)も付ける(ないと 403)。

## 5. ログ

標準エラー出力に出る。

| 記録 | 内容 |
| --- | --- |
| HTTP の要求ごと | メソッド・パス・ステータス・所要時間。`/healthz` は DEBUG |
| 質問ごと | 結果(`outcome`・`incomplete`、エラーの code、`cancelled`)、所要時間、LLM の呼び出し回数、Tool ごとの呼び出しと失敗の回数 |
| 異常(ERROR) | 原因が分かる内容(例外のメッセージとトレースバック、HTTP ステータス、LLM のエラーの `type`・`code`・`message`) |

正常系と業務エラーでは、質問・会話・検索語・回答・文書を記録しない。API キーはどの場合も出さない。

## 6. 開発・テスト

```sh
cd apps/chat
uv sync --locked
uv run ruff check
uv run ruff format --check
uv run pytest
```

つないだときの動作は、リポジトリのルートで `scripts/run-chat-integration-test.sh`([結合テストの README](../../tests/integration/chat/README.md))で確かめる。LLM はスタブで、外部には通信しない。
