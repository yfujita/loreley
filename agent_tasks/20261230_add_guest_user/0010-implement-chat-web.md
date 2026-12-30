# F5(chat・mcp)・F6(Web)の実装

## F5

`chat` は資格情報のない質問を `api` の代理資格情報で処理する(guest 無効は 401)。`mcp` はコード変更なし(設計 13.2。テスト1件追加)。検証(メインでも再実行): `apps/chat` 465 passed、`apps/mcp` 337 passed、ruff 成功。

## F6

auth-views-v0.2 の状態を実装(`tabUser`・`currentUser`・`UserMenu`・ログイン画面・Search・Chat・Admin のユーザー管理)。nginx はコメントのみ。検証: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build`・`test`(4927件)はメインでも再実行して成功。E2E 1030件は実装担当の実行で成功(メインは再実行していない。CI で確認する)。

## レビューで確認する点

- タブの利用者が未確定の間は `X-Loreley-Guest` を照合しない。最初の `me` が失敗したタブでは、Cookie 失効後に前の結果が残ったまま未ログイン扱いになりうる
- ログアウト後の「戻る」で `?q=` 付き履歴を開くと未ログインの権限で検索する(前の結果は出ない)

## F7 で直す箇所

- `apps/web/tests/real-backend/admin/userAccess.spec.ts`(未ログインはログイン画面へ、の前提)、`tests/integration/chat/test_40_auth.py`、結合テストの既存期待値(guest 無効化して残す)
- README(ルート、compose、`apps/web`・`apps/chat`・`apps/mcp`・`apps/api`)、`.env.example`、`CLAUDE_PROJECT.md`
