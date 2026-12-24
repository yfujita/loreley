# P1 設計書の改訂

## 実施した作業
- `system-designer` が `indexer-architecture-v0.13.md`(7.7 新設、P43 ほか)と `indexer-module-structure-v0.5.md` を作成した。旧版は変えていない(コピーはメインが作成)。
- `document-reviewer` のレビュー: Critical 0、Important 3、Suggestion 3、Nitpick 2。全件を反映した。再レビューはしていない(指摘は文言と置き場所の修正。P4 で README とあわせて確認する)。

## 判断
- 失敗の対応づけ・応答上限・`summary_model` の正本は arch 7.7。
- LLM 関連は P43(プランの承認による案で、確定事項ではない)。
- 範囲の検査(timeout・max_completion_tokens)は要約が無効でも行う。URL・キー・モデルの検査は有効時だけ。
- 既定値・上限値は README に書く(K39)。

## 未対応
- 停止時の一部は未決(P2 のテストで確定)。
- 「LLM プロバイダ未実装」の記述が残る他の最新文書: `product-design-v0.25.md`、`ui-admin-functions-v0.5.md`、`ui-design/admin/documents-v0.1.md`、`ui-design/admin-view-v0.1.md`(プランの範囲外。完了報告でユーザーに伝える)。
