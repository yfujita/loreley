# F8 再レビュー・画面レビューと軽微な指摘の対応

## 結果

- code-reviewer 再レビュー: Critical・Important なし、Suggestion 1
- test-reviewer 再レビュー: Critical・Important なし、Nitpick 3
- web-ui-reviewer(専用環境 `loreley-uireview`、LLM スタブ、レビュー後に削除): Critical・Important なし、Suggestion 2、Nitpick 1。document-reviewer(README の差分)は未実施

## 軽微な指摘の対応

対応: 実アプリで通らないページ内の guest 分岐の削除、メニューの「再試行中…」、狭い幅の guest 名の右寄せ、テスト2件の補強(`test_88`、0件の guest 文言)。
対応しない: データソース一覧の「再試行」成功後のフォーカス喪失(v0.1 からの既存動作で今回の範囲外)。
既知の残り: 利用者が未確定のタブでは guest 向け文言にならない(`useIsGuestTab` が false)。最初の `me` 失敗・期限切れ・ヘッダー欠落が重なると guest を持ち主として覚える。

## 検証(修正担当の実行)

web の静的検査・単体4948件成功。E2E 1032件中1件が60秒タイムアウト(未変更のデータソース登録画面。spec 16件と該当5回の再実行は成功)。api 結合 277 passed / 19 skipped。

## 画面レビューの未確認

公開構成の実データでの「有効化待ち」と同名ユーザー(画面は応答のモックで確認)、bfcache、Safari・Firefox、スクリーンリーダー。
