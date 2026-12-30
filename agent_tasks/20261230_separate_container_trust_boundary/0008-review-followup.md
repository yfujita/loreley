# 0008 コードレビュー指摘の反映と再検証

- nginx: `NEL`・`Report-To`・`Reporting-Endpoints`・`Strict-Transport-Security` を隠す。偽の chat と test_55、設計書 10.3・14.3 も追従。
- 設計書 AU-11 の表に「未知のクエリ 400」を追記(実装と一致させた)。
- 検証: chat の結合テスト全件 53 passed(反映前)。反映後は `-k "test_55 or test_50"` 12 passed、.github/scripts 177 OK(nginx のヘッダー追加だけなので範囲を絞った)。
- 次: test-reviewer と document-reviewer
