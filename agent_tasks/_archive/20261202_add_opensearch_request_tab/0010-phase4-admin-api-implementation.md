# 0010 フェーズ 4: Admin API と OpenAPI の実装(code-implementer)

実施日: 2026-12-03 / 比較基準 SHA: 6d39d7a。コミットはしていない。

## 0. 併記: フェーズ 3 の残指摘の設計書修正(document-writer。0009 の 1 章の 1〜4)

修正済み。内容: E 6.8 の 400 要約を UI 仕様 2.3 の文言(「リクエスト全体(JSON に包んだ大きさ)が 1 MiB 以内か確認してください」)に揃えた(`docs/v0.x` に旧文言「パスと本文の合計」は残っていない)/ 旧「例外はすべて 503」を「通信の例外は 503、ガード違反の専用例外は 500 `internal_error` の案(AAA-U-14)」に整理(C 3.8、D 3 章・4.8 (4)・AAM-P-30、B AAPI-P-46・7.2)/ `caplog` のテストは `configure_logging` 適用後の状態で確認すると前提を追記(C 8.5・11 章 17、D 7.3)/ B 2.3・11.8 にガード違反 500 の一言、機能設計 UC-21 に設計レビュー後の確認を追記。旧版・ui-design・apps・agent_tasks は未変更、新規 `-K-` なし。

## 1. 実装結果(`apps/api/` 配下の相対パス)

ソース(`src/loreley_api/`)
- 新規: `common/request_path.py`(パス条件 `is_relayable_path`: `/` 始まり・`//` 始まりでない・制御文字 U+0000〜1F・7F を含まない。サービスと中継層の両方が使う)、`infrastructure/opensearch/request_relay.py`(`OpenSearchRequestRelay`。公開は `get`・`head`・`close`。送信は private `_send_once` の 1 か所)、`admin/services/opensearch_request.py`(`OpenSearchRequestService`)
- 変更: `infrastructure/opensearch/ports.py`(`RelayedResponse`・`RelayUnavailableError`・`RelayGuardViolationError(reason)`・Protocol `RequestRelay`)、`infrastructure/opensearch/__init__.py`、`admin/base/constants.py`(`OPENSEARCH_REQUEST_METHODS`)、`admin/schemas/opensearch.py`・`request_bodies.py`(`OpenSearchRequestBody`/`OpenSearchRequestResponse`、`REQUEST_BODY_MODELS` に登録)、`admin/routers/opensearch.py`・`routers/__init__.py`(`send_opensearch_request`、tag `opensearch`)、`admin/app.py`・`dependencies.py`・`openapi_export.py`、`main.py`(relay を生成し `closers` に登録)

テスト(`tests/`)
- 新規: `infrastructure/opensearch/test_request_relay.py`(86 件)、`admin/services/test_opensearch_request.py`(35 件)、`admin/routers/test_opensearch_request.py`(66 件)、`fakes/fake_request_relay.py`、`fakes/test_fake_request_relay_protocol.py`
- 変更: `fakes/local_http_server.py`(`do_HEAD`・`keep_alive`・切断エラーの抑制)、`fakes/test_in_memory_readers_protocols.py`、`admin/conftest.py`・`factories.py`、`admin/test_openapi.py`・`test_openapi_export.py`(14→15 操作)、`architecture/dependency_rules.py`・`test_dependency_rules.py`(R5)、`architecture/test_read_only_rules.py`(R8 (f))、`test_main.py`(配線 1 件)

Web(生成のみ。手編集なし): `openapi/admin-v1.json`、`src/admin/api/generated/{index,sdk.gen,types.gen}.ts`、`@tanstack/vue-query.gen.ts`
- operationId `send_opensearch_request`、SDK `sendOpensearchRequest`、vue-query `sendOpensearchRequestMutation`、型 `OpenSearchRequestBody`(`method: 'GET' | 'HEAD'`・`path: string`・`body?: string | null`)・`OpenSearchRequestResponse`(`status`・`content_type`・`body`・`truncated`)・`SendOpensearchRequest*`

## 2. 判断・設計との差異

- **通信例外の扱い(設計 C 3.8 と差)**: 設計は「そのまま送出しサービスが 503 に写す」。実装は relay が `urllib3.exceptions.HTTPError`/`OSError` を `RelayUnavailableError` に包み、サービスが 503 `unavailable` に写す(サービス層は R5 により urllib3 を import できないため)。ガード違反 `RelayGuardViolationError` はサービスで変換せず、ミドルウェアが 500 `internal_error` にする。
- パス条件は同じ関数(`common/request_path.py`)を入口と送信層の両方が呼ぶ(2 層の条件が食い違わない)。
- R5: `urllib3.exceptions` は最長一致で別の所有者になるため、`request_relay.py` は `urllib3.exceptions.HTTPError` を属性アクセスで参照し、`urllib3.exceptions` の所有者設定は変えない。`dependency_rules.py` は `urllib3` の `files` に `request_relay.py` のみ追加。
- `method` の型は `Literal` ではなく `str`(OpenAPI にだけ `enum`)。`Literal` だと pydantic の `literal_error` が `unsupported` にならず検証表と食い違うため。
- `RELAY_RESPONSE_MAX_BYTES`(1 MiB)は `admin/base/constants.py` ではなく `request_relay.py` に置いた(relay のみが使うため)。
- body の孤立サロゲートは `errors="replace"` で `?` に置換(例外にしない)。

## 3. 設計書に追従が必要な点(フェーズ 7)

- C 3.8 の通信例外の記述(relay が `RelayUnavailableError` に包む)、`RELAY_RESPONSE_MAX_BYTES` の置き場所、`common/request_path.py` の追加(共有のパス条件)。
- 生成名・ファイル名の確定(`send_opensearch_request`/`sendOpensearchRequest`/`sendOpensearchRequestMutation`)。E・F の mutation ファイル名・hook 名は FMOD-U-14 のとおり確定。

## 4. 実装者が報告した注意点(code-reviewer で評価する)

- **パス正規化**: urllib3 はドットセグメント(`/a/../b` → `/b`)とフラグメントを正規化する。ホストは変わらない。ただし設定 URL にパスプレフィックスがある場合、`..` でプレフィックスの外に出られる。
- **TLS**: `verify_certs=True` で `ca_certs` 未指定のとき、urllib3 はシステムの既定ストアを使う。opensearch-py は certifi や `SSL_CERT_FILE`/`SSL_CERT_DIR` を使うため差がある。`CERT_NONE` ではホスト名検証もない。→ 既存の接続設定との差として評価・必要なら対応を決める(code-reviewer の指摘待ち)。

## 5. urllib3 の確認結果(AAA-U-15)

urllib3 2.8.0 で確認。
- `PoolManager.request(..., preload_content=False, retries=False, redirect=False)`。3xx は追従せずそのまま返る。
- 応答は `read(limit+1)` で読み、超えたら limit で切って `truncated=true`。
- 読み残しがある接続(上限で切った場合・読み取り失敗・HEAD)は `response.close()` のあとに `release_conn()`。閉じずに戻すと次の要求が `ResponseNotReady` などで壊れることを確認。完全に読んだ GET は keep-alive のままプールに戻す。
- 上限ちょうど+1 バイトは全部読み切って自動解放されるため、「閉じる」テストでは検出できない。そのためテストでは本文を上限の 2 倍にした。単純な挙動テストでは `close()` 抜けを検出できない(urllib3 が読み残しのある接続を捨てる・CPython の GC が参照のない応答を閉じる)ため、`response_events` スパイで「close が release_conn より先」を検証。`if not is_reusable:` を `if False:` に変える変異でこのテストだけが落ちることを確認し、元に戻した。
- 通信失敗・タイムアウト・切断は再試行せず 1 回だけ送って `RelayUnavailableError`。
- SSRF の対照実験: 素の urllib3 では `@host` 形式のパスで別ホストに到達する。入口と送信層のガードで拒否し、拒否した要求はサーバーに届かないことをテストしている。

## 6. 検証結果

実装者の報告に加え、メインエージェントが再実行して確認した。
- `apps/api`: `uv run pytest -q` → **3771 passed**(約 113 秒)、`uv run ruff check .` → All checks passed、`uv run ruff format --check .` → 255 files already formatted
- `apps/web`: `npm run gen:api:check` → exit 0、`npm run typecheck` → exit 0
- `ps` に pytest・uvicorn・vite の残りなし

## 7. 未対応事項・次のアクション

- Web 画面(フェーズ 5)、結合テストと実機確認(フェーズ 6)、設計書への実装結果の反映(フェーズ 7)は未実施。
- 次: API 差分に対する code-reviewer・test-reviewer(R8 (f) の検出器の自己テストと `test_request_relay.py` のスパイ型テストを含める)を Web のフェーズ 5 と並行して実施。結合テスト(フェーズ 6)はレビュー指摘の修正後に実施する。
