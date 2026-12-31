# P12 最終レビューと修正

| レビュー | 結果 | 対応 |
| --- | --- | --- |
| code-reviewer | Important 1(性能の CPU が掃除を含まない)ほか | ハーネス修正と報告への明記。再確認で可 |
| test-reviewer | Important 1(定期クロールが再開しないテストがない)、Suggestion 3 | すべて対応(AIT-23 追加など) |
| document-reviewer | Important 6、Suggestion 9 | すべて対応 |
| web-ui-reviewer | Important 1(再起動で失敗したジョブの案内が「再実行」へ誘導)、Suggestion 1 | 再開できる失敗理由に案内と導線を追加、再実行ダイアログに 1 文。画面の再確認を次に実施 |

- 再確認の任意の指摘 2 件(注記 1 文、コメント位置)も対応。`resumeView` の status が null の場合の表示(Nitpick)は対応しない(壊れた記録でしか起きない)。
- 性能は再計測していない(分けた値は未取得と報告に明記)。
- 検証: web Vitest 4995 passed・E2E(jobs・cross-cutting)402 passed、crawler tests/jobs 517 passed、crawler 結合テスト 51 passed、API 結合テスト 288 passed / 19 skipped。
- 対象外: `tests/integration/api/conftest.py:183` の E501、API 結合テスト README の既存の件数のずれ。
