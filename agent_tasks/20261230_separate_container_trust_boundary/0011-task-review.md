# 0011 タスクレビューと最終検証

## task-reviewer: 軽微な修正で完了可(Critical なし)
- Important(STATUS の未解決事項が不足): STATUS と PR 本文に反映。
- test_78 の説明が確認範囲より広い: 修正(docstring のみ)。
- 変更ファイル一覧: 下記。`.env` への接触(0006)は最終報告で伝える。

## 最終検証
- chat の結合テスト全件 53 passed(テストレビュー反映後)。
- api pytest 6030、chat 445、.github/scripts 177、api IT 285 passed/19 skipped、mcp IT 43、crawler IT 48、chat スモーク 3。
- mcp pytest 337(以降はコメントと README だけ)。

## 未解決事項
- ローカル構成では、ログイン中のブラウザで `mcp` の URL を開くと Cookie が `mcp` に届く(文書で対応)。公開方式の変更は別 Issue の候補。
- Loreley 全体を動かしての更新手順、公開構成(TLS プロキシ)の条件は未確認。
- CI の Linux での接続失敗の現れ方は、PR の CI で確認する。

## 次にやること
PR を作り `ci-result` を確認する。

## 変更ファイル(adfd617 から)
    M	.github/scripts/test_compose.py
    M	CLAUDE_PROJECT.md
    M	README.md
    M	apps/api/README.md
    M	apps/api/src/loreley_api/auth/cookies.py
    M	apps/api/src/loreley_api/auth/guard.py
    M	apps/api/src/loreley_api/auth/internal.py
    M	apps/api/src/loreley_api/auth/router.py
    M	apps/api/src/loreley_api/auth/schemas.py
    M	apps/api/src/loreley_api/identity/__init__.py
    M	apps/api/src/loreley_api/identity/authentication.py
    D	apps/api/src/loreley_api/identity/guest_credentials.py
    M	apps/api/src/loreley_api/identity/services.py
    M	apps/api/src/loreley_api/identity/tokens.py
    M	apps/api/src/loreley_api/main.py
    M	apps/api/tests/auth/conftest.py
    M	apps/api/tests/auth/test_guard.py
    M	apps/api/tests/auth/test_guest_access.py
    M	apps/api/tests/identity/test_guest.py
    M	apps/api/tests/search/routers/test_guest_scope.py
    M	apps/api/tests/test_route_protection.py
    M	apps/chat/README.md
    M	apps/chat/src/loreley_chat/auth.py
    M	apps/chat/src/loreley_chat/mcp_client.py
    M	apps/chat/src/loreley_chat/server.py
    M	apps/chat/tests/support.py
    M	apps/chat/tests/test_disconnect.py
    M	apps/chat/tests/test_log_output.py
    M	apps/chat/tests/test_mcp_client.py
    M	apps/chat/tests/test_server.py
    M	apps/mcp/README.md
    M	apps/mcp/src/loreley_mcp/bearer.py
    M	apps/web/README.md
    M	apps/web/nginx/default.conf
    M	deploy/compose/.env.example
    M	deploy/compose/README.md
    M	deploy/compose/compose.yaml
    M	scripts/lib/it-common.sh
    M	scripts/run-crawler-integration-test.sh
    M	tests/integration/admin-real-backend/compose.test.yaml
    M	tests/integration/api/README.md
    M	tests/integration/api/test_75_auth.py
    M	tests/integration/api/test_77_guest.py
    M	tests/integration/chat/README.md
    M	tests/integration/chat/compose.test.yaml
    M	tests/integration/chat/support.py
    M	tests/integration/chat/test_20_failures.py
    M	tests/integration/chat/test_40_auth.py
    M	tests/integration/chat/test_45_guest.py
    M	tests/integration/crawler/README.md
    M	tests/integration/crawler/compose.test.yaml
    M	tests/integration/crawler/test_62_web_boundaries.py
    A	apps/api/src/loreley_api/identity/delegated_credentials.py
    A	apps/api/tests/auth/test_delegated_access.py
    A	apps/api/tests/identity/test_delegated_credentials.py
    A	docs/v0.x/system-design/auth/auth-design-v0.3.md
    A	tests/integration/api/test_78_network_isolation.py
    A	tests/integration/chat/test_50_isolation.py
    A	tests/integration/chat/test_55_untrusted_chat.py
    A	tests/integration/chat/untrusted_chat.py
