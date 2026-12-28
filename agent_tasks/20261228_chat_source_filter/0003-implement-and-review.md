# 0003 実装・検証・レビュー

## 実装(P2〜P4)
- apps/chat: `source_ids` の受け付けと `ToolRunner` での範囲の強制。単体テスト。
- apps/web: 選択部品を `shared/` へ移し、Chat View に選択・会話中の表示を追加。単体・E2E・実バックエンドのスモーク。
- tests/integration/chat に `test_15_source_scope.py`、README 更新、追補設計書の状態を「実装済み」に。

## 検証(P5、修正前の状態)
- chat 結合テスト 26 件成功、実バックエンドのスモーク 12 件成功、E2E(admin・infrastructure・search・chat)898 件成功。

## レビュー
- code-reviewer: Critical/Important 0。Suggestion(設計書の状態欄)は対応済み。
- web-ui-reviewer: Important 1(会話中に一覧が0件になるとフォーカス消失)、Suggestion 2。
- test-reviewer: Critical 0、Important 2(断った取得の結果判定、`commit()` の同期反映が未検証)、Suggestion 6。
- 対応: Important 3件と安価な Suggestion を修正する(依頼中)。
- 見送り: 320x480 で固定部が上部バーに重なる(極端に低い画面のみ。375px 以上は問題なく、直すと入力欄の既存の高さ制御の変更が要る)。一覧の型の契約テスト(設計どおりスモークで確認)。
