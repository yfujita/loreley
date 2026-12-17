# タスクレビューへの対応

- 日付: 2026-12-17

## `task-reviewer` の結果と対応(Critical なし)

| 指摘 | 対応 |
| --- | --- |
| I: 名指しの一覧と Referer の扱いが未確認だと分からない | PR 本文と STATUS の「ユーザー判断待ち」に書いた |
| I: 未対応事項が最新の記録にない | 下の節と STATUS に書いた |
| S: 要件定義の下書き確認の扱いが記録にない | 下の節に書いた |
| S: エラーログの残存を追う先 | 完了報告でユーザーに、Issue が要るかを聞く |
| N: 0004・0005 に変更ファイルがない | 下の節に書いた(既存の記録は書き換えない) |

## 経緯の補足

- `0000` は下書き(着手前にユーザーが確認・修正する)だった。ユーザーのタスク実施の指示を、`0000` の内容で進めてよいという承認とみなした。`0000` は変えていない。

## 変更ファイル(0004 以降)

- `apps/web/nginx/default.conf`(`default "-"`)、`tests/integration/api/test_89_web_logs.py`、`tests/integration/api/README.md`
- `docs/v0.x/system-design/api/api-base-design-v0.9.md`、`docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`
- このタスクの作業記録と `STATUS.md`

## 未対応事項

- エラーログには検索語と Referer が出る場合がある(正常系の warn を含む。ユーザー判断で対象外)。
- Search API のアーキテクチャ設計書(v0.2 の 777・1047 行)と Search View のフロントエンド設計 v0.1 に、HO-93 を「推測・未対応」とする記述が残る。次の改版で直す。
- `/admin/assets/` の location に `access_log` を足す上書きは、テストで検出しない(静的ファイルの経路なので対応しない)。
