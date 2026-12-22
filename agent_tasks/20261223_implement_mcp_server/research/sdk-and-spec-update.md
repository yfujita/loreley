# MCP Python SDK と仕様の差分調査

> このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。

- 調査日: 2026-12-23
- 依頼の要旨: `agent_tasks/20261222_design_mcp_server/research/` の 2 件との差分と未確認の点を一次情報で確かめる(PyPI の版、ttlMs・cacheScope、未知の引数、TransportSecuritySettings、ロガー、テスト用クライアント)
- 対象の版: `mcp` 2.4.0(PyPI の最新。ソースはタグ v2.4.0)、MCP 仕様 2026-07-28 と 2025-11-25
- 方法: 公式のソース・仕様・文書を読んだ。**SDK の導入・実行はしていない**。「ソースで確認」は読んで確かめた意味。WebFetch は要約を返すため、引用は返された原文抜粋による。

## 結論

1. PyPI の最新は **2.4.0 のまま**。2.4.1 は PyPI に無い。仕様の Current は 2026-07-28 のまま。
2. SDK の既定は `ttlMs=0`・`cacheScope="private"`。仕様(2026-07-28)に適合するので、そのまま使える。
3. 未知の引数は**既定で黙って無視される**(ソースからの判断)。opt-in の設定は無く、追加の提案は却下された。自前の拒否が要る。第一候補は `MCPServer.call_tool` の上書き(解釈・未実行)。
4. 引数名は `enable_dns_rebinding_protection`・`allowed_hosts`・`allowed_origins`(ほかに `validate_host`・`validate_origin`)。設計書の記載と一致。
5. SDK のロガーは `mcp.*` に収まる。ただし `logger.exception` は ERROR なので、水準を ERROR にしても出る。依存の `sse_starlette.sse` は `mcp` の外にあり、DEBUG で応答の中身を出す。
6. テストは `Client(URL, mode=...)`。`"legacy"` で 2025-11-25、`"2026-07-28"` で版を固定、`"auto"` が既定。

止めた理由: 全論点に根拠が付いた(2 周)。実行しないと確かめられない点は「確度と不確かな点」に分けた。

## 論点ごとの根拠

### (1) 版と仕様の改訂

| 答え | 根拠 |
|---|---|
| `mcp` の最新は 2.4.0(2026-12-18) | [P1] `info.version` は 2.4.0。[P2] の先頭が "2.4.0: Fri, 18 Dec 2026"。[P3] `mcp/2.4.1/json` は 404 |
| v2.4.1 は GitHub だけ(前回と同じ) | [G1] v2.4.1(21 Dec)。主な内容は入れ子の深い JSON の拒否、ログ行の切り詰め(`%(message).4096s`) |
| 仕様の改訂なし | [S1] "The **current** protocol version is [**2026-07-28**]" |

依存の宣言(2.4.0、Python 3.12): `pydantic>=2.12.0`、`anyio>=4.9`、`httpx2>=2.10.0`、`starlette>=0.27`、`uvicorn>=0.31.1`([P1])。前回から変化なし。

### (2) tools/list の ttlMs・cacheScope

**仕様(2026-07-28)**([S2])

- "Servers MUST include caching hints on results with `resultType: "complete"`"(`server/discover`・`tools/list` など)
- "Servers **MUST** provide a `ttlMs` value that is `>= 0`."
- `0` は "immediately stale"(SHOULD)。
- `cacheScope` は `"public"` か `"private"`。"`"public"` is appropriate for lists of tools ... when they are identical for all users"。
- 2025-11-25 の Tools のページには、この 2 項目の記述が無い([S3]。取得した範囲)。

**SDK 2.4.0**

- `CacheableResult`: `ttl_ms: Annotated[int, Field(ge=0)] = 0`、`cache_scope: Literal["public", "private"] = "private"`。`ListToolsResult` はこれを継承([C1])。
- `CacheHint` の既定も `ttl_ms: int = 0`、`scope = "private"`([C2])。
- 変える場合は `MCPServer(cache_hints={"tools/list": CacheHint(ttl_ms=..., scope=...)})`([C3][C4])。適用は `ServerRunner._serialize`([C4])。

解釈: 既定のままで MUST を満たす。`public` は「適する」という説明で、要求ではない。`private`・`0` はクライアントが毎回取り直せる安全側の値。MCP-U-2 は「そのまま使う」でよい。旧版の応答にこの 2 項目が載るかは確かめていない。

### (3) 未知の引数

**既定の扱い**

- `ArgModelBase` の `model_config` は `arbitrary_types_allowed=True, hide_input_in_errors=True` だけで、`extra` の指定が無い([C5])。Pydantic の既定は `ignore` なので、未知のキーは捨てられ、Tool は実行される(解釈。未実行)。
- Issue #3067(黙って無視する)と #3646(opt-in の拒否)は、メンテナーが 2026-10-06 に not planned で閉じた([I1])。"I'm going to close this as not planned, along with #3067." 理由は "A per-tool option would be new public API"。回避策として、生の引数を自分で検証する方法が挙げられている。

**拒否する方法(候補)**

| 案 | 内容 | 評価(解釈) |
|---|---|---|
| A(第一候補) | `MCPServer` のサブクラスで `call_tool(self, name, arguments, context=None)` を上書きする。`arguments` のキーが `list_tools()` の `inputSchema["properties"]` に無ければ `ToolError` を送出し、あれば `super()` に渡す | `_handle_call_tool` は `self.call_tool(params.name, params.arguments or {}, context)` を呼ぶ([C3])。公開メソッドだけで済み、SDK の検証より前に生の引数を見られる |
| B | 生成された引数モデルの `model_config` に `extra="forbid"` を足して再構築する | SDK の内部(`_tool_manager`、`fn_metadata`)に依存する。検証エラーの応答に未知のキー名が載る |
| C | middleware で拒否する | provisional の API。設計方針(依存しない)に反する |

案 A の注意:

- `_handle_call_tool` は `ToolError` を INFO で `str(exc)` ごとログに出す([C3])。エラー文にキー名や値を入れない。
- 上書きした `call_tool` が直接送出すると、SDK の "Error executing tool <name>: " の接頭辞は付かない見込み(接頭辞を付けるのは `Tool.run`。[C6][C3])。
- `inputSchema` の `additionalProperties: false` の公開は、案 A だけでは行われない。仕様は、引数なしの Tool の例でこれを推奨しているが([S3])、引数ありの Tool の拒否を要求する記述は取得した範囲に無い。入力の検証は "Validate all tool inputs"(MUST)。

型や制約の違反は `ToolError` になり、ログには項目のパスだけが INFO で出る(値は出ない。[C3][C6])。

### (4) TransportSecuritySettings

[C7](Pydantic の `BaseModel`。モジュール `mcp.server.transport_security`):

| 引数 | 既定 |
|---|---|
| `enable_dns_rebinding_protection: bool` | `True` |
| `allowed_hosts: list[str]` | 空 |
| `allowed_origins: list[str]` | 空 |
| `validate_host: bool` | `True` |
| `validate_origin: bool` | `True` |

- `streamable_http_app()` は `transport_security: TransportSecuritySettings | None = None`、`host: str = "127.0.0.1"`([C3])。
- `transport_security is None and host in ("127.0.0.1", "localhost", "::1")` のときだけ自動で有効化([C8])。前回の結論どおり、明示して渡す。
- 検証順は POST の Content-Type(400)、Host(421)、Origin(403)。重複ヘッダーは拒否([C7])。

### (5) ロガー名と値が出うる箇所

ロガー名は `logging.getLogger(__name__)`(`get_logger` も同じ。[C9])。

| ロガー | 値が出うる箇所 | 水準 |
|---|---|---|
| `mcp.server.mcpserver.server`([C3]) | `"Tool %r rejected arguments: %r"`(Tool 名と項目のパス。値は出ない) | INFO |
| 同 | `"Tool %r failed: %r"`(Tool 名と `str(exc)`。`ToolError` の文面、未知の Tool なら "Unknown tool: <名前>"([C10])) | INFO |
| 同 | `"Tool %r raised an unexpected exception"`(トレースバック。例外の文字列に入力値が入りうる) | **ERROR** |
| `mcp.server.runner`([C4]) | `"dropped a frame received before the first request: %r"`(フレーム全体) | DEBUG |
| 同 | `"modern request handler raised"` ほか `logger.exception` | ERROR |
| `mcp.shared.jsonrpc_dispatcher`([C11]) | `"transport yielded exception: %r"` | DEBUG |
| 同 | `"handler for %r raised"` などの `logger.exception` | ERROR |
| `mcp.server.streamable_http`([C12]) | `"POST body is not JSON"`・`"... not a JSON-RPC message"`(`exc_info=True`。本文の断片が入りうる) | DEBUG |
| 同 | `"Error handling POST request"` などの `logger.exception` | ERROR |
| `mcp.server._streamable_http_modern`([C13]) | クライアント指定の method 名(`%r`)/`logger.exception` | DEBUG / ERROR |
| `mcp.server.streamable_http_manager`([C14]) | セッション ID/`"Stateless session crashed"` | INFO / ERROR |
| `mcp.server.transport_security`([C7]) | `"Invalid Host header: %r"`・`"Invalid Origin header: %r"`(先頭 256 文字) | WARNING |
| `sse_starlette.sse`([C15]。main ブランチ) | `"chunk: %s"`(SSE のイベント全体) | DEBUG |

`mcp.server.lowlevel.server` はサーバー名の DEBUG だけ([C8])。

解釈(設計書 7.1 への影響):

- `mcp` を ERROR 以上に固定すると INFO・WARNING・DEBUG は消える。ERROR の `logger.exception` は残るので、設計の「メッセージとトレースバックを捨てる」処理が必須。
- `sse_starlette` は `mcp` の配下ではない。今の設定(JSON 応答・購読なし)で SSE の経路を通るかは未確認だが、固定の対象に加えるのが安全。
- `MCPServer(log_level=...)` の既定は `"INFO"` で `logging.basicConfig` を呼ぶ。`None` なら設定しない([C3][C9])。`log_level=None` を渡す。
- 上の表は関係するモジュールを読んだもので、`mcp` の全モジュールの網羅ではない。MCP-V-7(DEBUG の全ログを調べる)は引き続き必要。

### (6) テスト用クライアント

`mcp.Client`([C16][D1][D2]):

```python
from mcp import Client

async with Client("http://127.0.0.1:8003/mcp", mode="legacy") as client:       # 2025-11-25
    assert client.protocol_version == "2025-11-25"
    result = await client.call_tool("list_sources", {})

async with Client("http://127.0.0.1:8003/mcp", mode="2026-07-28") as client:   # 版を固定
    ...
```

- `mode`: `"auto"`(既定。`server/discover` を試し、旧サーバーなら initialize)、`"legacy"`(initialize)、`MODERN_PROTOCOL_VERSIONS` の版の文字列(探索せず採用)。旧版の文字列は構築時に拒否される([C16])。
- `MODERN_PROTOCOL_VERSIONS = ("2026-07-28",)`、`LATEST_HANDSHAKE_VERSION = "2025-11-25"`([C17])。`initialize()` は `LATEST_HANDSHAKE_VERSION` を送り、古い版を選ぶ引数は無い([C18])。
- サーバーオブジェクトを渡すとインメモリ接続: `Client(mcp, raise_exceptions=True)`([D1])。解釈: HTTP を通らないので、Host・Origin の検証と要求本文の上限は試験できない。
- ヘッダーを変える場合は、`httpx2.AsyncClient(headers=...)` を `streamable_http_client(url, http_client=...)` に渡し、その transport を `Client` に渡す。`timeout=` を指定しないと既定の 5 秒になる([D2])。
- `list_tools()` は応答のキャッシュを使う(`cache_mode="use"`)。`ttlMs=0` なら毎回取り直す見込み(解釈)。

## 出典

すべて 2026-12-23 に開いて確認。`SRC` = https://raw.githubusercontent.com/modelcontextprotocol/python-sdk/v2.4.0/src

| ID | URL | 種別 |
|---|---|---|
| P1 | https://pypi.org/pypi/mcp/json | 公式 |
| P2 | https://pypi.org/rss/project/mcp/releases.xml | 公式 |
| P3 | https://pypi.org/pypi/mcp/2.4.1/json (404) | 公式 |
| G1 | https://github.com/modelcontextprotocol/python-sdk/releases | 公式 |
| S1 | https://modelcontextprotocol.io/specification/versioning | 公式 |
| S2 | https://modelcontextprotocol.io/specification/2026-07-28/server/utilities/caching | 公式 |
| S3 | https://modelcontextprotocol.io/specification/2025-11-25/server/tools.md | 公式 |
| C1 | SRC/mcp-types/mcp_types/_types.py | 公式 |
| C2 | SRC/mcp/server/caching.py | 公式 |
| C3 | SRC/mcp/server/mcpserver/server.py | 公式 |
| C4 | SRC/mcp/server/runner.py | 公式 |
| C5 | SRC/mcp/server/mcpserver/utilities/func_metadata.py | 公式 |
| C6 | SRC/mcp/server/mcpserver/tools/base.py | 公式 |
| C7 | SRC/mcp/server/transport_security.py | 公式 |
| C8 | SRC/mcp/server/lowlevel/server.py | 公式 |
| C9 | SRC/mcp/server/mcpserver/utilities/logging.py | 公式 |
| C10 | SRC/mcp/server/mcpserver/tools/tool_manager.py | 公式 |
| C11 | SRC/mcp/shared/jsonrpc_dispatcher.py | 公式 |
| C12 | SRC/mcp/server/streamable_http.py | 公式 |
| C13 | SRC/mcp/server/_streamable_http_modern.py | 公式 |
| C14 | SRC/mcp/server/streamable_http_manager.py | 公式 |
| C15 | https://raw.githubusercontent.com/sysid/sse-starlette/main/sse_starlette/sse.py | 公式(依存ライブラリ) |
| C16 | SRC/mcp/client/client.py | 公式 |
| C17 | SRC/mcp-types/mcp_types/version.py | 公式 |
| C18 | SRC/mcp/client/session.py | 公式 |
| D1 | https://py.sdk.modelcontextprotocol.io/v2/get-started/testing/ | 公式 |
| D2 | https://py.sdk.modelcontextprotocol.io/v2/client/transports/ | 公式 |
| I1 | https://github.com/modelcontextprotocol/python-sdk/issues/3646 | 一次 |

## 見つからなかったもの・調べていないもの

- Issue #3067 の本文と、そこに書かれた手動検証の方法(検索結果の要約だけ。URL: https://github.com/modelcontextprotocol/python-sdk/issues/3067 )。
- Claude Code と Inspector の挙動は今回の範囲外(前回調査のまま)。

## 確度と不確かな点

- 確認済み(公式の一次情報): 版、仕様の版、キャッシュの要求と SDK の既定値、`TransportSecuritySettings` の引数名、ロガーの記述、`Client` の `mode`。
- 未実行(実装時に確かめる): 未知の引数が無視されること、案 A で拒否できること、`Client` のコード例、`tools/list` の実際の応答。
- `sse_starlette` のソースは main ブランチで、ロックされる版とは違う可能性がある。
- ソースは v2.4.0。2.4.1 が PyPI に出て採用する場合、ロガーと JSON の解析の差分を見直す。
