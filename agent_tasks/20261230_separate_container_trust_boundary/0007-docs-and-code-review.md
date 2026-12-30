# 0007 README 更新(フェーズ 5)とコードレビュー

## README
- document-writer がルート・deploy/compose・api/chat/web・tests/integration の README、.env.example、CLAUDE_PROJECT.md を更新。
- 更新手順は最小構成で確認(旧版で down → 新版 up は成功。down なしは Pool overlaps で失敗し、down → up で復旧)。Loreley 全体の更新は未確認。

## code-reviewer: 修正後可(Critical なし)
| 指摘 | 対応 |
| --- | --- |
| Important: main.py のコメントが行長超過 | 修正。api の ruff 成功 |
| Suggestion: NEL・Report-To・Strict-Transport-Security が chat から通る | 採用。Reporting-Endpoints と合わせて proxy_hide_header を足し、設計書 10.3 と test_55 も直す(実行中の結合テストの後に反映) |
