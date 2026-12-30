# F10 タスクレビューと対応

## 結果

`task-reviewer`: Critical なし、Important 2、Suggestion 7、Nitpick 2。要件・完了条件とプラン F0〜F9 は実施済み。

## ユーザーの回答(2026-12-30)

- **破棄の要件の例外2つを受け入れる**。(a) 最初の `me` の失敗・期限切れ・プロキシの `X-Loreley-Guest` 欠落が重なると Search・Chat に前の利用者の表示が残る (b) ログアウト後の「戻る」で URL の `?q=` の検索語が復元され、未ログインの権限で検索される(前の結果は出ない)
- **承認後の画面の追記はこのまま**: guest が管理・アカウント画面を開くと白い画面からログイン画面へ移る、「再試行中…」の表示

## 対応

- I1: 設計書2つの状態を「実装済み」にし、D34〜D38 を確認済み、未決3件を確認結果に直した
- I2: 画面設計9章と PR 本文に例外を書いた
- PR 本文に D29・利用者索引喪失のリスクと回数制限の実際の見え方を追記
- `conftest.py` の docstring を修正

## 対応しないもの

- データソース一覧の「再試行」後のフォーカス喪失(v0.1 からの既存動作)
- `.claude/rules/e2e-testing.md` に `account/` がない(本タスクの範囲外)
- chat・mcp の結合テストの lint が CI で動かない(既存の CI 構成。本タスクの範囲外)
- 0012 の設計追記は document-reviewer を通していない(コード再レビューで実装との一致を確認)

## 記録の補足(これまでの記録の記載漏れ)

- 0012・0013 に伴う変更: `apps/web`(`tabUser.ts`・`currentUser.ts`・`UserMenu.vue`・`TokensPage.vue`・`PasswordPage.vue`・`UsersTable.vue` とテスト)、`apps/api/tests`、`tests/integration/{api,chat}`、設計書2つ
- 0014: README 類と `.env.example`。0015: ファイル変更なし

## 変更したファイル

設計書2つ、`tests/integration/api/conftest.py`、本記録、`0015`、`STATUS.md`。
