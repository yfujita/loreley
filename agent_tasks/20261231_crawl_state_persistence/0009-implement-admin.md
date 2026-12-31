# P9 Admin API と Admin View

- API: 起動の本文・`requested`・202 応答に `resume_if_available`、ジョブ詳細に `resume_if_available`・`resume`。
- Web: 起動ダイアログのチェックボックス(既定オフ)、再実行ダイアログの案内、ジョブ詳細の「再開」表示。
- 検証: api pytest 6063 passed・ruff 成功、web の gen:api:check・typecheck・lint・format:check・build 成功、Vitest 4974 passed、E2E(admin・infrastructure)820 passed。
- 指定範囲外の変更: API 結合テストの `requested` の期待値に `resume_if_available` を追加(未実行)。
- UI レビューで確認する点: sources v0.9 の `aria-describedby` は付けていない(label 内にあり二重読みになるため)。
- P10 への追加: 状態なしで再開指定した起動が `resume.mode=new`・`no_saved_state` になる API 結合テスト。
