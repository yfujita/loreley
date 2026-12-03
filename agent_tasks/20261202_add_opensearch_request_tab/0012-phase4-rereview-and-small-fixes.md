# 0012 フェーズ 4 の再レビューと軽微な修正(メインエージェント)

実施日: 2026-12-03 / 比較基準 SHA: 6d39d7a。コミットはしていない。

## 1. 再レビューの結果(0011 の修正分)

### code-reviewer(再レビュー)
総評「このまま進んでよい」。Critical・Important なし。Important 1(TLS の CA)は解消、Important 2(`..`)はユーザー判断どおりコード変更なしでフェーズ 7 に記録。Suggestion(設定 URL のクエリ)と Nitpick 2 件(R8 (f)、Basic 認証の文字コード)も解消。関連 1258 件を読み取り専用で再実行し通過。
- 確認: `default_ca_certs` は公開されている `opensearchpy.Connection` のアンダースコアなしの staticmethod(副作用は環境変数の読み取りと certifi の import のみ)。`urlsplit` で IPv6・プレフィックスは保たれ、クエリ・フラグメントは捨てられる。ユーザー情報は `check_url` が拒否し認証ヘッダーの二重付与なし。authority が引数の path で変わらない不変条件は入口と relay の両方の検査で保たれる。`relay` から `opensearchpy` を import していない。
- 指摘(残り): [Suggestion] `verify_certs=False` のときも CA を渡している(opensearch-py は渡さない)。`SSL_CERT_DIR` だけを設定した環境で EP-15 だけ 503 になりうる。[Nitpick] テストが直接 import する `certifi` が dev 依存に未宣言。[Nitpick] 非 latin-1 の資格情報で起動時の例外に 1 文字が出る(読み取りクライアントと同じ既存の挙動。対応不要)。

### test-reviewer(再レビュー)
総評「このまま進んでよい」。Critical・Important なし。I-1(二重スラッシュ)・I-2(OpenAPI スキーマ)は解消(変異の模擬で新テストが落ちることを確認)。TLS・チャンク・2 サーバー・スパイ・R8 (f) の追加テストは妥当で空振りなし。TLS と relay の 112 件を 5 回連続で実行して flaky なし。
- 指摘(任意): S-1 `openssl` がないと TLS の検証 9 件が丸ごと skip される(この環境では openssl あり・skip なし。リポジトリに CI 設定が見当たらない)。通信なしで済む `test_the_verification_settings_are_those_of_the_pool`(`test_request_relay_tls.py`)を openssl 非依存にする案、CI/環境変数で skip を失敗にする案。S-2 `certifi` の宣言。S-3 `test_main.py` の certifi ケースは opensearch-py が `certifi.where()` を属性呼び出しする実装に依存(コメントで前提を明記するとよい)。Nitpick: `self_signed_certificate.py` が `pytest.skip` に依存、`test_main.py` の `verify_certs=False` のテストが警告を出すか未確認。

## 2. 対応(メインエージェントが直接実施。数行の軽微な修正のため)

- `infrastructure/opensearch/connection.py`: `resolve_ca_certs` の先頭に `if not config.verify_certs: return None` を追加。docstring を更新(戻り値はファイルのパスか `None`、検証しないときは CA を渡さない理由、`SSL_CERT_DIR` のディレクトリは検証時に opensearch-py でも失敗する既存の制約)。
- `tests/infrastructure/opensearch/test_connection.py`: `test_no_ca_is_given_when_the_certificates_are_not_verified`(明示パスの有無の 2 通り、`SSL_CERT_DIR` 設定下で `None` になる)を追加。
- `pyproject.toml`: dev グループに `certifi` を追加し、`uv lock` で `uv.lock` を更新(2 行)。
- 対応しなかったもの(理由): test-reviewer の S-1(openssl 非依存の最小検証・skip の失敗化)、S-3(コメント)、Nitpick は任意のため見送り。openssl を使う TLS テストはこの環境で skip なしで通過し、リポジトリに CI 設定がなく、skip を失敗にする運用は既存の流儀にないため。要望があれば後続で対応する。非 latin-1 資格情報の件は対応不要。

## 3. 検証結果(メインエージェントが実行)

- `apps/api`: `uv run ruff check .` → All checks passed(途中で行の長さ E501 を 2 件直した)、`uv run ruff format --check .` → 258 files already formatted、`uv run pytest -q` → **3871 passed**(Web 実装の検証と並行したため 481 秒)
- `apps/web`: `npm run gen:api:check` → exit 0(OpenAPI は変わっていない)

## 4. 設計書に追従が必要な点(フェーズ 7。0011 の 5 章に追加)

- C 3.8: 「`verify_certs=False` のときは CA を渡さない」、`resolve_ca_certs` の戻り値(検証するときだけ CA のファイルパス)。

## 5. 未対応事項・次のアクション

- フェーズ 5(Web)は実行中(結果待ち)。フェーズ 6(結合テスト・実機確認)は、実物の `web` を Docker でビルドするため、フェーズ 5 の完了後に実施する。
- フェーズ 7(設計書へ実装結果を反映)、Web の code-reviewer・test-reviewer・web-ui-reviewer、タスクレビューは未実施。
