# 0002 P1 設計書

## 実施内容

- system-designer が設計書8件を新版で作成(`chat-api-v0.2`、`chat-api-architecture-v0.2`、`chat-api-module-structure-v0.2`、`ui-chat-functions-v0.2`、`ui-chat-frontend-v0.2`、`ui-search-frontend-v0.4`、`system-design-v0.14`、`product-design-v0.28`)。
- web-ui-designer が `ui-design/chat-view-v0.3.md` を作成。
- document-reviewer: Critical 0、Important 2(UI 仕様の「確定」表記、Chat 無効時の一覧読み込みの食い違い)。メインが反映し、Suggestion 3〜6(到達しない状態の明記、`commit()` の理由と E2E、結果の形が想定外のときは `McpFailureError`、共有部品テストの依存)も反映した。

## 判断(承認不要の指示による採用。ユーザー未確認)

`instructions` は固定の1文面、送って断った `get_document` は成功と記録、断る固定英語文、呼ばずに断った検索も `status: searching` を送りうる、ログに範囲を出さない、外部送信の説明は変えない。詳細は各設計書。

## 次

P2・P3 の実装。
