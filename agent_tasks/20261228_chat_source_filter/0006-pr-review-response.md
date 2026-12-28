# 0006 PR #169 のレビューコメントへの対応

指摘2件はコードで確認して妥当と判断し、対応した。

- Important: 読み直しの結果が0件だと `SourceMenu` が消え、未反映のチェックが失われる。`SourceFilter.vue` で、メニューが消える前(`flush: 'pre'`)に `commit()` する。回帰テストを `ChatPage.sources.test.ts` に追加(修正前に失敗することを確認)。
- Suggestion: Search API は読めないデータソースを一覧から除くが検索はできるため、注記を「一覧にないデータソースも、対象に含めたままです。」に変更。テストと chat-view-v0.3・ui-chat-functions-v0.2 も更新。

## 検証
apps/web: lint・format・typecheck・build 成功、単体 4572 件、E2E chat・search 133 件成功。admin・infrastructure の E2E と実バックエンドは CI に任せる。
別エージェントの再レビューは省いた(変更が小さく、回帰テストで確認できるため)。
