# F8 コードレビュー・テストレビュー(1回目)

## code-reviewer(Critical 0 / Important 1 / Suggestion 1)

- Important: 最初の `me` が失敗したタブでは、Cookie 失効後も前の利用者の内容が残り guest の画面として続く(`tabUser.ts:35,53`、Admin・トークン画面も)。**ユーザー回答(2026-12-30): 直す**。(a) 未確定の間は最初の目印を覚え、食い違えば破棄。(b) Admin と `/account/`(ログイン以外)は `me` が guest なら未確定でも破棄。設計書2つはメインが改めた
- Suggestion: ログアウト後の「戻る」で検索語が出る → コードは変えず画面設計に明記した
- サーバー側は指摘なし

## test-reviewer(Critical 0 / Important 3 / Suggestion 3 / Nitpick 2)

すべて対応する。I1 発行口テストに `web` 経由の対照と 404 の期待、I2 回数制限の結合テストで `rate_limited` を検査、I3 `TokensPage` の `me` 失敗分岐、S4 guest の 0 件案内、S5 同時発行のロック検出、S6 代理資格情報の値の前後一致、N7 ルート列挙の空振り確認、N8 `test_88` の guest 有効を明示。

## 次にやること

`code-implementer` が修正し、再レビューする。
