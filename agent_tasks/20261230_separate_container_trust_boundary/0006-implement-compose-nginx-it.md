# 0006 実装: compose・nginx・静的検査・結合テスト(フェーズ 3・4)

- code-implementer が実施。backend/frontend 分離、chat・mcp の cap_drop/no-new-privileges、nginx の /api/chat/、test_compose.py、結合テスト(test_50・55・78 と追従)。
- 担当の検証: .github/scripts 177 件 OK、nginx -t・compose config OK、api IT 285 passed/19 skipped、mcp 43、crawler 48、chat のスモーク 3。chat IT は 52 passed/1 failed(テストの期待値の誤り)→ 修正後 `-k "test_40 or test_50 or test_55"` 20 passed。全件はメインが再実行する。
- ruff: 結合テストの api/conftest.py:183 の E501 は既存。
- 実装者が `grep -rn deploy` で `.env` のコメント 1 行に触れた(値・キーの出力なし)。
- メインの修正: `apps/api/.../main.py` の発行口のコメント。
