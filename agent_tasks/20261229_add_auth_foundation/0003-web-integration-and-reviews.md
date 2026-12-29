# 0003 Web・compose・結合テスト・README とレビュー対応

## 実施

- 段2e(nginx・`account` アプリ・利用者メニュー)、3a(Admin のユーザー画面)、3b(compose・結合テスト)、4(実バックエンドのスモーク・README)を `code-implementer` が実装した。
- `CLAUDE.md` の「認証なし」の前提を実態に合わせて直した(メインが実施。参照先に認証の設計を追加)。
- レビューと対応(指摘はすべて対応した)
  - `code-reviewer`: Critical 0 / Important 1 / Minor 4(bfcache、権限の除去、guard の必須化、照合待ちの上限、MCP の文言)
  - `web-ui-reviewer`: Critical 0 / Important 2 / Minor 6(「戻る」の表示、フォーカス、文字サイズなど)
  - `test-reviewer`(別 worktree。終了後に削除): Critical 1(結合テストの期待文言が古い)/ Important 3 / Minor 4

## 判断

- データソースの選択行に説明は出さない(EP-01 が `description` を返さない。画面仕様 5.2 との差)。
- `.github/scripts/ci_changes.py` を、`deploy/compose/**` の変更でも `ci-scripts` が走るようにした(compose の静的テストのため)。

## 設計との差分

- `Username`・パスワード規則・Origin 正規化は `common` に置いた。`password`・`name` の対にならないサロゲートは 400。
- nginx に `/account` → `/account/` の 301 を足した。

## 未対応

- Claude Code で API トークンのヘッダーを付けた接続、TLS プロキシを含む公開構成は未確認。
- `mcp` の全体の回数制限(毎秒 10)は仮の値で、負荷の実測をしていない。
- `.claude/rules/e2e-testing.md` に `account/` とポート 15176 の記載がない(指示ファイルのため未変更)。
- `PasswordPage` の `me` 取得失敗後の「再試行」でフォーカスが外れる。
- グループ、監査ログの画面は作っていない(設計書 D3・17 章)。
