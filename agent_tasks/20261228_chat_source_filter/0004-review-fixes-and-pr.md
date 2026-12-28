# 0004 レビュー指摘の修正と PR

## 修正
- 会話中に一覧が0件になったときのフォーカス消失(ChatPage.vue)とテスト。
- テスト補強(断った取得の `not_found`、`commit()` の同期反映、ほか Suggestion)。
- 「一覧にありません」の印が分かるよう、Chat だけタグの横間隔を広げた(chat-view-v0.3 に反映)。

## 検証(修正後)
- apps/chat: ruff・pytest 353 件成功。
- apps/web: lint・format・typecheck・build 成功、単体 4571 件成功、E2E chat・search 133 件成功。
- 実バックエンドのスモーク 12 件成功。
- admin・infrastructure の E2E と chat 結合テストは修正前の実行(成功)のまま。修正は Chat View と Chat だけが使う表示の間隔、テストに限られ、chat の実装は変えていないため再実行せず、CI に任せる。

## 未対応(見送り)
- 320x480 で固定部が上部バーに重なる(極端に低い画面のみ)。
- 一覧の型の契約テスト(実バックエンドのスモークで確認する)。

## 次
PR の CI 確認、task-reviewer。
