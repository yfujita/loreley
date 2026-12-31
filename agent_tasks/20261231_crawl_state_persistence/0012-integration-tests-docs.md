# P8 再確認と P10 結合テスト・README

- P8 再確認: code-reviewer・test-reviewer とも可(指摘は解消、新しい Critical / Important なし)。
- 追加: CIT-70(Web)・CIT-71(FS)の SIGKILL → 再開 → 完了、AIT-22(状態なしの再開指定は新規)。README を更新。
- 検証: crawler 結合テスト 51 passed、API 結合テスト 287 passed / 19 skipped、crawler の結合テストの ruff 成功。
- 対象外: `tests/integration/api/conftest.py:183` の ruff E501 は本ブランチで変えていない既存の行。
- 判断: 再開の数値設定は、他の Crawler の調整値と同じく compose.yaml からは渡さない(README に記載)。
- 次: P11 性能計測。
