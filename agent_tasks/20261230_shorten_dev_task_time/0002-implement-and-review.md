# 実装とレビュー

## 実施した内容

- agent-dev-workflow(PR yfujita/agent-dev-workflow#4、0.2.0)
  - `task-workflow.md`: 「判断の権限」「軽微なタスクの進め方」「検証と再検証」を追加。設計の確認はレビュー反映後にまとめる。タスク分割の検討と、回答待ち中の作業継続を追加
  - エージェント定義(planner・requirements-clarifier・system-designer・code-implementer)と README を整合
- Loreley
  - 未マージの `feature/shorten-task-time` の checkout から `update.sh` で反映
  - `.claude/rules/e2e-testing.md`・`apps/web/README.md`: 「全件」の行を、影響する経路の代表的な spec に置き換えた。`account/`・`users/` の記載漏れを直した
  - `CLAUDE_PROJECT.md`: 結合テストのローカル実行範囲を追加

## 判断と理由

- 「軽微な判断の委任を着手時に確認する」(Issue の改善案)は、レビューコメントの推奨に従い、共通ルールの既定の権限にした
- 依存・設定の変更は、ローカルでは 4 アプリの代表と `infrastructure/` にする。`apps/web` の `.md` と `tests/real-backend/` 以外の変更は、CI が E2E 全件を実行する(`ci_changes.py`)
- 認証・利用者の切り替えに関わる経路は、ローカルでも省かない
- ユーザーの指示により、プランの承認は取っていない

## レビュー

`document-reviewer`: Critical なし。Important 6件、Suggestion 5件、Nitpick 1件。すべて反映した。反映分の再レビューはしていない(指摘どおりの文言修正のため。再実行した検証は下記)。

## 検証

- agent-dev-workflow の単体テスト 20件成功
- `update.sh --dry-run` と適用、`task-workflow.md` が配布元と一致
- `apps/web` の `npm run format:check` 成功
- 表に書いた spec のパスが存在し選択されることを確認(`--list`。`results.spec.ts`・`pageRestore.ts` はファイルの存在を確認)
- E2E・単体テスト・結合テストは実行していない(コードの変更がない)

## 未対応事項

- 効果の計測(レビューコメントの追加候補)。次の実タスクで所要時間の内訳を確認する
- agent-dev-workflow の `v0.2.0` のタグ付け(ユーザー)
- 新しいセッションでのエージェント定義の認識は未確認
