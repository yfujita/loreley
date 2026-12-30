# 20261230_separate_container_trust_boundary

> ユーザーの指示(2026-12-30「Issue #171のタスクを作成して対応して。本タスクはユーザー承認不要なので、PR作成まで実施して。」)により、agent が Issue #171 の本文から作成した。本文は以下のとおり(見出しの階層は本文のまま)。

## 背景

PR #170(#166)の外部レビューの指摘です。社内公開の前に対応します。

現在の compose は全コンテナが同一ネットワークにあり、OpenSearch の Security Plugin は無効です。そのため `chat`・`mcp`・`web` のいずれかが侵害されると、利用者の資格情報がなくても OpenSearch に直接アクセスできます(利用者・セッション・索引の読み書きを含む)。影響はセッションの有効期限に限りません。

また `chat` は利用者のセッショントークンをそのまま `mcp` に渡すため、侵害されると利用中の管理者の権限で Admin API を呼べます(`docs/v0.x/system-design/auth/auth-design-v0.1.md` 13.1)。

## やること

- [ ] compose のネットワークを分け、`chat`・`mcp`・`web` から OpenSearch(と不要な内部サービス)へ到達できないようにする
- [ ] `chat`・`mcp` には、管理操作に使えない検索専用の短命な代理トークンを渡す設計を検討する
- [ ] OpenSearch の Security Plugin の有効化の要否を検討する

## 完了条件

- [ ] `chat`・`mcp`・`web` のコンテナから OpenSearch へ接続できないことをテストで確認する
- [ ] 設計書・README を更新する

