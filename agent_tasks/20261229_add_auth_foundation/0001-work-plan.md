# 0001 作業プラン: 認証・認可基盤(Issue #166)

- メインが作成した。実装の段取りは設計書 `docs/v0.x/system-design/auth/auth-design-v0.1.md` 18 章が正本で、本書は工程だけを示す。
- 承認: ユーザー指示「本タスクはユーザー承認は不要なので、PR作成まで実施して」(2026-12-29)により省略
- ブランチ `feature/auth-foundation`、レビューの比較基準 `4cb1752`
- 受け入れ基準: 要件定義の「完了条件」

## 工程

1. 設計: `system-designer`(auth-design-v0.1)、`web-ui-designer`(ui-design/auth-views-v0.1)。`document-reviewer` でレビューして反映
2. 実装(`code-implementer`、設計書 18 章の段)
   - 段1: スキーマ・`auth_store`・`identity`・設定・依存ルール
   - 段2(並行): 2a Auth API と guard / 2b Search の認可 / 2c Admin API / 2d `mcp`・`chat` / 2e nginx・`account`・利用者メニュー
   - 段3: Admin のユーザー画面、compose・結合テスト
   - 段4: 実バックエンドのスモーク、README
3. レビュー: `code-reviewer`、`test-reviewer`、`web-ui-reviewer`
4. 検証(メイン、直列): 各アプリの単体・lint、Web の build・E2E、結合テスト、実バックエンドのスモーク
5. PR 作成、`ci-result` の成功確認、`task-reviewer`

## 前提の確認(2026-12-29)

- `nginx:1.30.8-alpine` に `--with-http_auth_request_module` がある(`nginx -V`)
- `argon2-cffi` 25.1.0 が slim イメージに入り、64 MiB・3 回・並列 4 で約 0.15 秒(arm64)

## ロールバック

PR の revert。追加する索引は `loreley-users`・`loreley-sessions` の 2 つで、既存の索引の形は設計書に従う。
