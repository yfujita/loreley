# サーバー側の確認レビュー

- code-reviewer: Critical 0、Important 0、Suggestion 1(LLM のイベントの NaN などが `internal_error` になる)
- test-reviewer: Critical 0、Important 0、Suggestion 1(期限のテストが遅い CI で不安定になりうる)
- 2 件ともメインが直した(`llm.py` の解析で NaN・Infinity を拒否、テストの期限を 1 秒に)。`apps/chat` の ruff と pytest は成功。この修正の再レビューはしていない
- `0028` の「未確認」は、この修正で `llm_invalid_response` になった(`1e999` のような数は対象外)

## 次にやること

メモリ上限の回答を反映して、サーバー側の PR を作る。
