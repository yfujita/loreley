# 調査: Python SDK による単独 MCP Server の構成

> このファイルは外部情報の調査結果と推奨であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-22
- 依頼の要旨: `api` と別コンテナの読み取り専用 MCP Server(Search API を HTTP で呼ぶ、Streamable HTTP、localhost のみ、認証なし、Origin 検証必須、対象は Claude Code)について、SDK・サーバー構成・検証・HTTP クライアント・公開経路・依存の固定を調べ、推奨を示す。
- 調べた版: 公式 SDK `mcp` 2.4.0(PyPI の最新)と v2.4.1(GitHub のタグのみ)、MCP 仕様 2026-07-28、httpx2 2.18.1、FastMCP 4.2.11、Nginx の現行文書
- プロジェクトの版: Python 3.12.16、Nginx 1.30.8、Docker 20.10.13、Compose v2.3.3、手元の Claude Code 2.1.354
- 方法: 公式文書、公式リポジトリのソース(タグ v2.4.0・v2.4.1)、PyPI・GitHub の API を読んだ。**SDK の導入・実行はしていない**。「ソースで確認」は、読んで確かめたという意味で、動作確認ではない。

## 1. 結論と推奨

| 論点 | 推奨 | 確度 |
|---|---|---|
| 1. SDK | 公式 SDK `mcp` の 2.x(`MCPServer`)。`mcp>=2.4,<3` とし、`uv.lock` で固定 | 高 |
| 2. 構成 | `MCPServer.streamable_http_app(...)` が返す Starlette アプリを、自前の `uvicorn.run` で単一プロセス起動。`stateless_http=True`、`json_response=True`、`json_cancel_on_disconnect=True`、`subscriptions=False` | 高(Claude Code との実接続は未確認) |
| 3. 検証 | SDK 組み込みの `TransportSecuritySettings` を**必ず明示して渡す**。Host はループバック 3 種、Origin の既定は**空**(Origin 付きはすべて 403) | 高(Claude Code が Origin を送らないことは未確認) |
| 4. HTTP クライアント | `httpx2.AsyncClient` を lifespan で 1 つ作って共有。Tool 全体の期限を別に設ける。MCP 側では再試行しない。`/healthz` は死活のみ | 高(秒数は提案) |
| 5. 公開経路 | `mcp` を `127.0.0.1` に直接 publish。Nginx は変更しない | 高 |
| 6. 固定 | 上限 `<3` とロック。provisional の API(middleware など)に依存しない | 高 |

特に注意する点:

- `mcp.run(host="0.0.0.0")` のように起動し、`transport_security` を渡さないと、**Host・Origin の検証が無効になる**。コンテナでは 0.0.0.0 で待ち受けるため、踏みやすい。
- v2.4.1(2026-12-21)は GitHub にあるが、**PyPI には未公開**。いま入れられる最新は 2.4.0。

## 2. プロジェクトの前提

- 3 つの Python アプリは Python `>=3.12,<3.13`、`uv.lock` とハッシュで固定し、範囲は「下限と次のメジャー未満」で書く(`apps/api/pyproject.toml:5-17`)。
- api のロック: anyio 4.16.0、pydantic 2.14.4、starlette 1.10.0、uvicorn 0.54.0、httpx2 2.16.2(httpx2 は dev のみ。`apps/api/pyproject.toml:22`)。実行時の HTTP クライアントは同期の urllib3。
- 起動は `uvicorn.run(app, log_config=None, access_log=False)` の単一プロセス。クエリや ID をログに出さない方針で、`uvicorn.access`・`urllib3` などを ERROR に固定する(`apps/api/src/loreley_api/common/logging_setup.py`)。
- HEALTHCHECK は、外部に接続しない `/healthz` を標準ライブラリの urllib で確認する(`apps/api/Dockerfile:85-92`)。
- api は publish せず、web だけが `127.0.0.1:8090` に出る(`deploy/compose/compose.yaml:278-289`)。Nginx が中継するのは `/api/` のみ(`apps/web/nginx/default.conf:85`)。
- Search API の最悪時間(計算値): 検索・取得は約 30 秒、`GET /sources` は約 90 秒。全体の期限はない(`docs/v0.x/system-design/api/search/search-api-architecture-v0.2.md:683-691`)。
- `document_id` の形式は `[0-9a-f]{64}`(`apps/api/src/loreley_api/search/base/constants.py:35`)。
- SD 6.2 の Origin の既定案は `http://localhost:*`、`http://127.0.0.1:*`。

## 3. 調査結果

### 3.1 SDK の候補

| 選択肢 | 概要 | 利点 | 欠点・リスク | 相性 |
|---|---|---|---|---|
| **公式 `mcp` 2.x(推奨)** | 2.4.0(2026-12-18)。MIT。仕様 2026-07-28 と、それ以前の全改訂を同じサーバーで扱う | 現行の安定系。検証・ステートレス・型からのスキーマ生成を内蔵 | 2.0 から約 5 か月で、マイナー版の動作変更が多い | httpx2・anyio・pydantic が既存と一致 |
| 公式 `mcp` 1.x | 1.30.0(2026-09-07) | 実績が長い | 保守系(重大なバグと脆弱性のみ)。2026-07-28 に対応しない。新規採用だと後で移行が必要 | 低 |
| FastMCP 4.2.11 | 第三者製。Apache-2.0。`mcp>=2.3,<3` に依存 | 機能が多い | 依存が増える。リリースが頻繁(12 月だけで 4.x の安定版 5 本)。`http_app()` は Host・Origin 保護が**既定で無効** | 3 Tool には過剰 |
| 公式の低レベル `Server` | 同じパッケージ | 制御が細かい | スキーマ生成と引数の検証を自作することになる | 不要 |

依存の互換(`mcp` 2.4.0 の宣言。PyPI):

| 依存 | SDK の要求(Python 3.12) | 既存のロック | 判定 |
|---|---|---|---|
| Python | >=3.11 | 3.12.16 | 可 |
| pydantic | >=2.12.0 | 2.14.4 | 可。mcp 側の下限は 2.12 以上にする(既存アプリの `>=2.9` は使えない) |
| anyio | >=4.9 | 4.16.0 | 可 |
| starlette | >=0.27 | 1.10.0 | 可 |
| uvicorn | >=0.31.1 | 0.54.0 | 可 |
| httpx2 | >=2.10.0 | 2.16.2 | 可 |

- SDK は下限だけを宣言し、上限は原則付けない。SDK 自身の開発ロックは starlette 1.6.0、uvicorn 0.35.0、httpx2 2.12.0 で、**このリポジトリの版より古い**。宣言上は互換だが、同じ組み合わせが上流で試験済みとは言えない(V-1)。
- 新しく入る主な間接依存: `mcp-types`、`jsonschema`、`opentelemetry-api`、`pyjwt[crypto]`、`python-multipart`、`sse-starlette`。OpenTelemetry は、SDK 本体を設定しない限り何もしない。
- FastAPI は不要。SDK が Starlette アプリを返す。

### 3.2 単独サーバーの構成

`MCPServer(...)` の引数は「何を提供するか」、`run()`・`streamable_http_app()` の引数は「どう配信するか」に分かれる。前者に `port` などを渡すと `TypeError` になる。

構成の骨子(設計の説明用。未実行):

```python
mcp = MCPServer("loreley", version=..., instructions=..., lifespan=lifespan,
                subscriptions=False, log_level=None)
app = mcp.streamable_http_app(
    streamable_http_path="/mcp", stateless_http=True, json_response=True,
    json_cancel_on_disconnect=True, transport_security=security)
uvicorn.run(app, host="0.0.0.0", port=..., log_config=None, access_log=False,
            timeout_graceful_shutdown=10)
```

`mcp.run()` ではなくアプリを取り出して自前で起動する理由は、`run()` が uvicorn の `access_log` や停止の期限を指定できないため(ソースで確認)。既存アプリの起動方法とも揃う。

| 設定 | 効果 | このプロジェクトで選ぶ理由 |
|---|---|---|
| `stateless_http=True` | 旧仕様(2025-11-25 以前)のクライアントにもセッションを作らない。GET・DELETE は 405 | 3 Tool とも読み取り専用で、サーバーからクライアントを呼び返さない。公式文書もその場合は無償で使えるとしている。2026-07-28 の要求は、この設定に関係なく常にセッションなし |
| `json_response=True` | SSE でなく、1 つの JSON で応答する | 進捗通知を使わない。仕様上クライアントは JSON と SSE の両方に対応必須。Nginx のバッファリングの問題も起きない |
| `json_cancel_on_disconnect=True` | JSON 応答でも、切断時に Tool を取り消す(2026-07-28 の要求のみ) | 既定では、切断後も最後まで動く。旧仕様+ステートレスでは取り消されないので、期限(3.4)が要る |
| `subscriptions=False` | `subscriptions/listen` を無効にする | Tool の一覧は変わらない。有効だと、`json_response=True` でも SSE の長い接続が残り、停止を妨げうる |

- **lifespan**: サーバーの起動時に 1 回だけ入り、全要求で共有される(v1 では要求ごとだった)。HTTP クライアントを置くのに適する。Tool からは `ctx.request_context.lifespan_context` で読む。単独で動かすので、マウント時に lifespan が動かない問題は起きない。
- **停止**: 接続が残っていると停止が終わらない、という Issue が未解決(#1272、#1739)。上の構成なら長い接続が残らず、Tool にも期限があるので影響は小さい見込み(推測。V-5)。uvicorn の `timeout_graceful_shutdown` と、compose の `stop_grace_period: 30s` を併用する。
- **末尾スラッシュ**: 経路は `/mcp` の 1 つ。Starlette は既定で `/mcp/` をリダイレクトするため、既存の方針(リダイレクトしない)に合わせて `app.router.redirect_slashes = False` とし、案内する URL は `/mcp` に統一する。
- **エラー**: モデルに見せる失敗は `ToolError`(`is_error=true`)。その他の例外は「Error executing tool 名前」だけがクライアントに出て、詳細はサーバーのログに残る。`MCPError` は JSON-RPC のエラーになり、モデルには見えない。Search API の 400・404・503 は `ToolError` が合う。
- **ログ**: `log_level=None` で、SDK はログを設定しない。httpx2 は要求の URL を INFO で出す(ソースで確認)ので、検索語が残らないよう `httpx2`・`httpcore2` も ERROR に固定する。
- **要求の上限**: 本文は既定 4 MiB(超過は 413)。`max_request_body_size` で、api と同じ 1 MiB まで下げられる。
- **応答の上限**: SDK に組み込みの上限はない。公式文書は middleware で制限する例を示すが、middleware は provisional。Tool の処理の中で判定するほうが安定する。

### 3.3 Origin・Host の検証

SDK に組み込みがあり、旧仕様・新仕様の両方の経路で、MCP の処理より前に働く(ソースで確認)。

| 条件 | 動作 |
|---|---|
| `transport_security` 未指定で、`host` 引数が `127.0.0.1`・`localhost`・`::1` | 自動で有効。Host は `127.0.0.1:*`・`localhost:*`・`[::1]:*`、Origin は同じ 3 つの `http://` 形 |
| `transport_security` 未指定で、`host` がそれ以外(`0.0.0.0` など) | **検証なし。すべて受け付ける** |
| Host が許可リストにない、ない、または重複 | 421 |
| Origin が許可リストにない、または重複 | 403 |
| Origin がない | 通す |
| POST の Content-Type が `application/json` でない | 400(Host・Origin より先に判定) |

`streamable_http_app()` の `host` の既定は `127.0.0.1` なので、省略しても偶然有効になる。ただし暗黙の挙動に頼らず、明示する。

許可リストの書式(2.4.0 以降):

- 大文字と小文字を区別しない完全一致。
- 末尾の `:*` は「任意の数字のポート」。**ポートなしには一致しない**。`localhost` と `localhost:*` は別の項目。
- Origin は `moz-extension://*` のように、スキーム全体も書ける。`http://*`・`https://*` は効かない。
- `Origin: null` は、一覧に書かない限り 403。
- `validate_host`・`validate_origin` で個別に無効にできる。

仕様(2026-07-28)は、Origin の検証を **MUST**、不正な Origin への 403 も **MUST** とし、ローカルではループバックだけで待ち受けることを SHOULD とする。コンテナ内は 0.0.0.0 が必要なので、ホスト側の `127.0.0.1` への publish で同じ効果を得る。

**推奨**:

- `allowed_hosts = ["127.0.0.1:*", "localhost:*", "[::1]:*"]`
- `allowed_origins` の既定は空。設定(例: `LORELEY_MCP_ALLOWED_ORIGINS`)で追加できるようにする。
- 理由: 必須クライアントの Claude Code はブラウザではない。SD 6.2 の既定(`http://localhost:*`)だと、利用者の手元で動く任意のローカル Web アプリの Origin を許可してしまう。
- SD 6.2 の決定を変えるので、**ユーザーの判断が要る**。SD の案のままでも仕様には適合する。
- `/healthz` は検証の対象外(MCP の経路だけに効く)なので、HEALTHCHECK に影響しない。

### 3.4 HTTP クライアントとヘルスチェック

**クライアント**: `httpx2.AsyncClient`。SDK の必須依存なので追加の費用がなく、既存 3 アプリのテストでも使っている。Pydantic が保守する httpx の後継で、BSD-3-Clause。api の実行時と同じ urllib3 は同期なので、非同期の Tool ではスレッドに逃がす必要があり、採らない。

| 項目 | httpx2 の既定 | 推奨 |
|---|---|---|
| 再利用 | — | lifespan で 1 つ作り、終了時に閉じる(公式の推奨) |
| タイムアウト | 接続・読み取り・書き込み・プール待ちが各 5 秒。**全体の期限はない** | 接続 3 秒、読み取り 35 秒。加えて Tool 全体を `anyio.fail_after(40)` で囲む |
| 環境変数のプロキシ | `trust_env=True` | `False`(既存の HEALTHCHECK がプロキシを使わないのと同じ考え) |
| リダイレクト | 追わない | 既定のまま |
| 再試行 | なし | なし(api が OpenSearch に対して 2 回再試行するため、重ねると負荷が増える) |

- 40 秒の根拠: Claude Code の `MCP_TIMEOUT` は「各要求への応答が始まるまで」の既定が 60 秒。JSON 応答は完了まで何も返さないので、それより短くする。一方、検索・取得の最悪は約 30 秒なので、それより長くする。`list_sources` の理論上の最悪(約 90 秒)は、途中で打ち切ってエラーにする。秒数は計算による提案。
- **Admin API への到達防止**: httpx2 は URL の `..` を畳み、既存の `%xx` はそのまま残す(ソースで確認)。`document_id` を連結すると、`/api/admin/` へ抜けるおそれがある。対策は、(1) Tool の入力スキーマで `^[0-9a-f]{64}$` に限る、(2) `quote(id, safe="")` を通す、(3) 呼ぶのは固定の GET 3 本だけにする。これは仕様の重複ではなく、接続先を守るための検査と位置づける。

**ヘルスチェック**: SDK には用意がなく、`@mcp.custom_route("/healthz", methods=["GET"])` で足す。常に認証なしになる。既存と同じく、外部に接続せず 200 を返すだけにする。api の停止を含めると、api の障害で `mcp` まで unhealthy になる。api の異常は Tool のエラーで伝える。compose では `depends_on: api: condition: service_healthy` とし、`web` と揃える。

### 3.5 公開経路

| 観点 | 直接 publish(推奨) | web(Nginx)で `/mcp` を中継 |
|---|---|---|
| 変更 | `mcp` に `127.0.0.1:${MCP_HOST_PORT}:<port>` を足すだけ | `default.conf` に location を追加し、web のイメージを再ビルド |
| Admin API への影響 | なし。このポートからは `/mcp` と `/healthz` しか見えない | Admin API と同じ口になる。公開範囲を広げるとき、分けて制御しにくい |
| Host | `127.0.0.1:<port>` がそのまま届く | 既定では上流の名前に置き換わり、SDK が 421 にする。`proxy_set_header Host $http_host` が必須 |
| Origin・`Mcp-*` | そのまま | 既定で引き継がれる |
| バッファリング | 無関係 | 既定は有効。JSON 応答なら実害なし。SSE では SDK が `X-Accel-Buffering: no` を返し、Nginx はこれに従う |
| タイムアウト | 無関係 | `proxy_read_timeout` は既定 60 秒(連続する読み取りの間隔)。Tool の期限より長くする。超えると HTML の 504 |
| 末尾スラッシュ | アプリの設定だけ | `location = /mcp` で完全一致にする。`/mcp/` は既存の `location /` で 404 |
| 障害の範囲 | web が落ちても使える | web の停止・再配備の影響を受ける |
| 欠点 | ホストのポートが 1 つ増える | 上記の設定を保守し続ける |

**直接 publish を推奨する**。MVP には中継で得られる利点(TLS の終端、認証、入口の一本化)がなく、設定ミスの余地だけが増える。compose の「入口は web に一本化」は Admin View と Admin API についての記述で(`compose.yaml:183`)、矛盾しない。ただし、公開範囲の説明(同 20 行目以降)に `mcp` を足す必要がある。

検証の方針: Host・Origin の検証は、経路に関係なく `mcp` 側で行う。後で中継に変えても、`$http_host` を渡せば同じ許可リストで動き、パス `/mcp` も変わらない。Nginx 1.30.8 は、上流への HTTP/1.1 が既定(1.29.7 以降)。

### 3.6 依存の固定と保守性

- SDK は SemVer で、公開 API の破壊的変更は次のメジャーだけ。ただしマイナー版でも、provisional の API の変更、依存の下限の引き上げ、仕様に合わせる修正が入る。実際に 2.4.0 では、エラー文言・HTTP ステータス・Tool の JSON の空白が変わった。**テストで文言や整形を固定しない**。
- 修正が入るのは、各系列の**最新版だけ**。固定したまま放置すると、脆弱性の修正を受けられない。過去の勧告には、サーバー側のセッション枯渇(2.2.0 で修正)と、要求本文の無制限読み込み(2.1.0 で修正)がある。どちらも 2.4.0 では修正済み。
- 3.0 の時期や内容の公表は見つからなかった。ロードマップは、仕様の新しい改訂に合わせて対応版を出す方針だけを示す。
- `mcp-types` は `mcp` と同じ版に固定される。直接の依存には書かない。
- **推奨する直接依存**: `mcp>=2.4,<3`、`httpx2>=2.16,<3`、`anyio>=4.16,<5`、`pydantic>=2.12,<3`、`pydantic-settings>=2.6,<3`、`starlette>=1,<2`、`uvicorn>=0.32,<1`。`cli` などの extra は入れない。
- **v2.4.1**: GitHub では 2026-12-21 にリリース済みだが、公開ワークフローが `cancelled` で、PyPI の `mcp/2.4.1` は 404(1.30.1 も承認待ちで未公開)。中止の理由は分からない。サーバー側の主な差分は、入れ子の深い JSON の解析の堅牢化で、構成の選定には影響しない。実装の開始時に公開済みなら、それを使う。

## 4. 実装の冒頭で検証する必須項目

文献で確定できず、構成の選定に影響するもの。失敗したら設計を見直し、承認を得てから本実装に進む。

| ID | 確かめること | 方法 | 失敗したとき |
|---|---|---|---|
| V-1 | `mcp` 2.4 系が、リポジトリの版(starlette 1.10 系、uvicorn 0.54 系、pydantic 2.14 系、httpx2 2.16 以降)で動く | `uv lock` で解決し、Tool 1 つの最小サーバーを Python 3.12.16 のイメージで起動する。2026-07-28 と 2025-11-25 の両方で `tools/list`・`tools/call` を送る | 該当する依存の上限を下げる |
| V-2 | Claude Code が、3.2 の設定(ステートレス・JSON 応答・購読なし)で接続できる | `claude mcp add --transport http` で登録し、3 Tool を呼ぶ。使われた仕様の版をサーバーで記録する。`MCP_PROTOCOL_NEGOTIATION=legacy` でも試す | `json_response` を外す、次に `subscriptions` を既定に戻す |
| V-3 | Claude Code が Origin を送らず、Host が許可リストに一致する | V-2 の際に、受け取った Host と Origin の有無を記録する。`localhost` と `127.0.0.1` の両方で試す | 送られた Origin だけを既定の許可リストに加える |
| V-4 | コンテナで 0.0.0.0 に待ち受けても、検証が有効 | publish したポートに、`Content-Type: application/json` を付けて送る。不正な Origin は 403、不正な Host は 421、Origin なしは 200。自動テストにも残す | 検証を自前の ASGI middleware に移す |
| V-5 | 接続が残っていても、猶予内に停止する | Claude Code をつないだまま、および Tool の実行中に `docker compose stop mcp` を行い、時間と終了コードを見る | 停止の期限を調整する |

V-2 と V-3 は、別の調査(Claude Code)で確定すれば、確認だけに縮められる。

## 5. 確度と不確かな点

**確認済み(公式文書とソースの両方)**: 検証の既定値と書式、ステートレスと JSON 応答の動作、lifespan が 1 回であること、`subscriptions=False`、ヘルスチェックの方法。
**公式の単一情報源**: 版と依存の宣言(PyPI)、サポート方針(SDK のリポジトリ)、Nginx の既定値、Claude Code のタイムアウト(公式文書)、仕様の MUST・SHOULD。

不確かな点:

- Claude Code は 2.1.323 以降で 2026-07-28 に対応する(公式文書)。手元の 2.1.354 は該当するが、**Origin を送るかの記載は、公式文書でも変更履歴の確認できた範囲でも見つからなかった**。SDK の文書は「ブラウザ以外は Origin を送らない」とするが、Claude Code を名指ししたものではない。
- FastMCP は配備の文書と PyPI の情報だけで評価した。
- SDK には、版のヘッダーが本文と食い違う要求を旧仕様として処理する未解決の Issue がある(#3863)。読み取り専用・認証なしの構成への影響は小さいと考える(推測)。
- タイムアウトの秒数は、既存設計の計算値から出した提案で、実測ではない。

**ユーザーの判断が要る点**: (1) Origin の既定を空にするか(SD 6.2 の変更)。(2) 直接 publish とホスト側のポート番号。(3) `list_sources` を 40 秒で打ち切ること。

## 6. 出典

すべて 2026-12-22 に参照。

| 情報 | URL | 公開・更新日 | 種別 |
|---|---|---|---|
| `mcp` の版と依存 | https://pypi.org/pypi/mcp/json | 2.4.0: 2026-12-18 | 公式 |
| SDK のリリース | https://github.com/modelcontextprotocol/python-sdk/releases | v2.4.1: 2026-12-21 | 公式 |
| v2.4.1 の公開ワークフロー(cancelled) | https://github.com/modelcontextprotocol/python-sdk/actions/runs/50808368662 | 2026-12-21 | 公式 |
| SDK v2 の文書(全文。実行・配備・旧クライアント・エラー・移行) | https://py.sdk.modelcontextprotocol.io/v2/llms-full.txt | 日付なし(2.4.0 に言及) | 公式 |
| SDK のソース v2.4.1(`transport_security.py`、`streamable_http_manager.py`、`_streamable_http_modern.py`、`lowlevel/server.py`、`VERSIONING.md`、`DEPENDENCY_POLICY.md`、`ROADMAP.md`) | https://codeload.github.com/modelcontextprotocol/python-sdk/tar.gz/refs/tags/v2.4.1 | 2026-12-21 | 公式 |
| SDK のセキュリティ勧告 | https://api.github.com/repos/modelcontextprotocol/python-sdk/security-advisories | 最新 2026-10-05 | 公式 |
| 停止の Issue #1272・#1739、版の判定の Issue #3863 | https://api.github.com/repos/modelcontextprotocol/python-sdk/issues/1272 (ほか /1739、/3863) | 2025-08-14、2025-12-05、2026-11-16 | Issue |
| MCP 仕様 Streamable HTTP | https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http | 2026-07-28 版 | 仕様 |
| httpx2 の版・配布物(README・CHANGELOG・ソース) | https://pypi.org/pypi/httpx2/json | 2.18.1: 2026-12-07 | 公式 |
| httpx2 のタイムアウト | https://pydantic.dev/docs/httpx2/advanced/timeouts/ | 日付なし | 公式 |
| httpx2 の非同期 | https://pydantic.dev/docs/httpx2/guides/async/ | 日付なし | 公式 |
| FastMCP の版 | https://pypi.org/pypi/fastmcp/json 、https://pypi.org/pypi/fastmcp-slim/json | 4.2.11: 2026-12-22 | 公式(第三者製品) |
| FastMCP の HTTP 配備 | https://gofastmcp.com/deployment/http | 日付なし | 公式(第三者製品) |
| Nginx の proxy モジュール | https://nginx.org/en/docs/http/ngx_http_proxy_module.html | 日付なし | 公式 |
| uvicorn の設定 | https://uvicorn.dev/settings/ | 日付なし | 公式 |
| Claude Code の MCP | https://code.claude.com/docs/en/mcp | 日付なし(2.1.323 以降に言及) | 公式 |
| Claude Code の変更履歴(先頭部分だけ確認) | https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md | 日付なし | 公式 |
