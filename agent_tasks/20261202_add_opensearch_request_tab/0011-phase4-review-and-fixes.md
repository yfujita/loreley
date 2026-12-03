# 0011 フェーズ 4 のレビュー(API)と指摘への対応

実施日: 2026-12-03 / 比較基準 SHA: 6d39d7a。コミットはしていない。

## 1. code-reviewer(API 差分)の結果

総評「修正後可」。Critical なし、Important 2 件。書き込み系メソッドを送る経路、送り先ホストを差し替える経路は見つからなかった(入口の検証・`_send_once` の実行時検査・R8 (f) の AST 検査・偽サーバーでの動作検査の 4 重)。関連テスト 716 件を読み取り専用で再実行し通過。

- **Important 1(実装の問題)**: `ca_certs_path` 未指定・`verify_certs=True` のとき、urllib3 はシステムの既定ストア、opensearch-py は SSL_CERT_FILE → SSL_CERT_DIR → certifi の順で CA を選ぶ。HTTPS 検証ありの環境で EP-15 だけ 503 になりうる(設計 C 3.8 の「読み取りと同じ接続設定」に実質反する)。→ 方法 A で修正。
- **Important 2**: パスプレフィックス付き設定 URL では `..` で送り先がプレフィックスの外に出る(urllib3 がドットセグメント除去。`%2e%2e` は除かれない。ホストは変わらない)。→ **ユーザー判断(2026-12-03): 設計書に明記して受け入れる。コードは変えない。** AAA-U-11・AAPI-U-15 に「プレフィックス付き URL では `..` で外に出られるが、単一ホストの信頼環境の範囲として受け入れる。urllib3 はドットセグメントを除き、フラグメントを捨てる」と記録する(フェーズ 7)。
- Suggestion: 設定 URL にクエリがあると送信 URL が壊れる(`http://os:9200?x=1` + `/_cat/indices` → `/?x=1/_cat/indices`)。→ 修正。
- Nitpick: R8 (f) の検出器がクラスの `_send_once` 内の送信を厳密に見ていない / Basic 認証の文字コード(opensearch-py は latin-1)→ 修正。

## 2. test-reviewer(API テスト)の結果

総評「十分(軽微な不足あり)」。Critical なし、Important 2 件。受け入れ基準 1〜4 と 0007 追加分(パス不変条件・500・caplog)はほぼ漏れなく検証。R8 (f)・R5 の検出器は空振りなし。変異確認 33 件を検出(実装は元に戻したことを `diff -q` で確認済み)。関連 911 件・全体 3771 件通過。

- **Important I-1**: `test_the_path_is_appended_to_the_configured_url_without_a_double_slash` が空振り(スタブの `path` は http.server が先頭 `//` を正規化。`rstrip("/")` を外しても通る)。
- **Important I-2**: OpenAPI スキーマの中身(`method` の enum など)が未検証(`method: str` に変えても全テストが通る)。
- Suggestion: S-1 TLS の写像が未検証 / S-2 `\`・`/@host`・`/%40host` とパスプレフィックスのテストなし / S-3 スパイ型テストが GC 由来の `close` を拾う余地 / S-4 チャンク転送の応答が未検証 / S-5 `is_relayable_path` の直接テストなし。Nitpick 3 件。

## 3. 対応結果(code-implementer。13 項目すべて対応。項目 5 はユーザー判断によりコード変更なし)

ソース(`apps/api/` 配下):
- `infrastructure/opensearch/connection.py`: `resolve_ca_certs(config)` を追加(明示した `ca_certs_path` を優先、なければ opensearch-py の `Connection.default_ca_certs()` に委譲=SSL_CERT_FILE → SSL_CERT_DIR → certifi。順序を複製せず委譲し、certifi を直接依存にしない)。`__init__.py` で export。
- `infrastructure/opensearch/request_relay.py`: コンストラクタを `OpenSearchRequestRelay(config, *, ca_certs)` に変更(`config.ca_certs_path` は使わない。relay から opensearchpy は import しない)。設定 URL を `urlsplit` し、`scheme://netloc` + パス部分(末尾 `/` 除く)+ 引数の path で送信先を組み立てる(クエリ・フラグメントは使わない)。Basic 認証は `urllib3.make_headers(basic_auth=…)["authorization"]`(latin-1。opensearch-py と同じ。非 latin-1 のパスワードは relay 生成時に `UnicodeEncodeError`だが、読み取り用クライアントが先に作られるため挙動は変わらない)。
- `main.py`: `resolve_ca_certs(config.opensearch)` の値を relay に渡す。

テスト:
- 新規: `tests/fakes/self_signed_certificate.py`(`openssl` コマンドで自己署名証明書を生成。SAN は `IP:127.0.0.1`。`openssl` がなければ skip。新しい依存なし)、`tests/infrastructure/opensearch/test_request_relay_tls.py`(6 件)、`tests/common/test_request_path.py`(41 件)
- 変更: `tests/fakes/local_http_server.py`(`tls_context`、`StubReply.chunked`、`path` のコメントを事実に修正)、`tests/fakes/test_fake_request_relay_protocol.py`、`tests/infrastructure/opensearch/test_request_relay.py`(request_line での検証、`\`・`/@h:p`・`/%40h:p` などの 2 サーバー構成テスト(GET/HEAD)、プレフィックス付き URL の `..` を「ユーザー判断で受け入れた仕様」として現状固定、`ResponseEvents` で GC 由来の `close` を除外、チャンク転送、`PoolManager.clear()`、誤ったオプションの期待をメッセージ集合で検証)、`test_connection.py`(`resolve_ca_certs` の優先順と `default_ca_certs()` との一致)、`tests/test_main.py`(HTTPS 配線を `explicit-path`・`ssl-cert-file`・`certifi` の 3 通り)、`tests/admin/test_openapi.py`(EP-15 のスキーマの中身 2 テスト)、`tests/architecture/test_read_only_rules.py`(クラスの `_send_once` 内の送信がちょうど 1 個の検査 `find_relay_exchange_without_exactly_one_send`、負例 2 件、`import urllib3, urllib3.exceptions` の見逃しを `imports_the_urllib3_body` で修正し 14 ケース)

変異確認(元に戻し diff で一致確認済み): `rstrip("/")` 削除 → 新テスト 2 件が落ちる / `if not is_reusable:`→`if False:` → スパイのテストが落ちる / PoolManager の `ca_certs` 無視 → TLS 2 件 / `cert_reqs` を常に `CERT_NONE` → TLS 3 件 / `main` が `resolve_ca_certs` を使わない → `certifi` ケース / `method` の enum 削除 → OpenAPI 新テスト / R8 (f) の「送信ちょうど 1 個」検査を外す → 新負例 2 件。

## 4. 検証結果(メインエージェントが再実行して確認)

- `apps/api`: `uv run pytest -q` → **3869 passed**(skip なし = `openssl` あり)、`uv run ruff check .` → All checks passed、`uv run ruff format --check .` → 258 files already formatted
- `apps/web`: `npm run gen:api:check` → exit 0(OpenAPI は変わっていない)

## 5. 設計書に追従が必要な点(フェーズ 7)

- C 3.8: relay のコンストラクタ `(config, *, ca_certs)`、TLS の CA は `resolve_ca_certs`(明示パス → opensearch-py の `default_ca_certs()`)で決め `main` が渡す、設定 URL のクエリ・フラグメントは使わない、認証ヘッダーは opensearch-py と同じ latin-1、通信例外を `RelayUnavailableError` に包む(0010)、`common/request_path.py` の追加、`RELAY_RESPONSE_MAX_BYTES` の置き場所(`request_relay.py`)。
- AAA-U-11・AAPI-U-15: パスプレフィックス付き URL の `..`(ユーザー判断で受け入れ)を記録。AAA-U-14(ガード違反は 500)・AAA-U-15(読み止めで接続を閉じる。urllib3 2.8.0 で確認)の確認済み事項を追記。
- B 7.2 の「送り先は設定済みの OpenSearch だけ」にプレフィックス付き URL の注記。
- テスト構成(D 7.1〜7.3)に TLS テスト・`tests/common/test_request_path.py` を反映。

## 6. 未対応事項・留意点

- TLS のテストと `test_main` の HTTPS のテストは `openssl` コマンドがないと skip する(CI に `openssl` がある前提)。
- テストが `certifi` を直接 import する。certifi は opensearch-py の推移依存で `pyproject.toml` に宣言していない(テスト依存として宣言するかは code-reviewer の再レビューで判断)。
- `verify_certs=False` の relay は urllib3 の `InsecureRequestWarning` を出す(opensearch-py も同様)。
- 再レビュー(code-reviewer・test-reviewer。今回の修正差分の確認)は未実施 → 0012 以降で記録。
- 次: フェーズ 6(結合テスト・実機確認)を開始。並行して Web 実装(フェーズ 5)が実行中。
