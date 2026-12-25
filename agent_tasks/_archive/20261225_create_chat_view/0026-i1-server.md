# I1: Chat のサーバー側

## 実施したこと(`code-implementer`)

- CHAT-V-1〜8: すべて合格(専用の compose プロジェクトで、実際の `mcp`、LLM・Search API のスタブ、最小の Chat API、Nginx 1.30.8)。V-7 の対象は既存の Search View。V-6 は一時的な Vite 設定。V-6・V-7 は画面の本実装後にもう一度確かめる
- `apps/mcp`: `LORELEY_MCP_ALLOWED_HOSTS` を追加
- `apps/chat`(`loreley_chat`): 本実装と単体テスト、Dockerfile、README

## 検証(メインが再実行)

`apps/chat`・`apps/mcp` とも `uv lock --check`・`ruff check`・`ruff format --check`・`pytest` が成功(256 件、298 件)。`.github/scripts` の単体テスト 167 件と `apps/chat` の `docker build` は `code-implementer` の実行結果(成功)。

## 設計との差と判断

- 無効時も `LLM_MAX_CALLS` の型と範囲は検証する(CAA 7.1 の書き方と小さく違う。I2 で設計書を合わせる)
- 設計にない防御: ログでの API キーの伏せ字、エラー本文の読み取り期限 5 秒、単独サロゲートの拒否、httpx2 の接続数の上限を外す
- 生成中の停止では、uvicorn が `CancelledError` のトレースバックを ERROR で出す(本文・入力値は含まない)

## 次にやること

- I2: compose・`.env.example`・Nginx・結合テスト・CI・README、CHAT-U-7 の計測、MA の「未実装」表記の修正
- サーバー側のレビュー(code-reviewer / test-reviewer / document-reviewer)は I2 の後にまとめて行う
