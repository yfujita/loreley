# 作業プラン(承認待ち)

調査でメインエージェントが必要な文脈をそろえたので、planner は呼ばずに直接作成した。

## 完了条件

- loreley の配布対象ファイルが agent-dev-workflow と一致し、lock がある。
- loreley 固有の情報が `CLAUDE_PROJECT.md` と固有ルールに残っている。
- `update.sh --dry-run` が「Already up to date」になる。
- PR の `ci-result` が成功する。

## 案(ユーザー確認が必要)

1. **配布元の修正を先に行う**: agent-dev-workflow で 0001 の指摘(テストのバージョン固定、`readable-code` の参照、紛らわしい表記)を直し、別 PR にする。VERSION は 0.1.0 のまま(タグがまだ無いため)。
2. **プロンプト本文のログ**: loreley では現状どおり保存する。`.claude/settings.json` の `env` に `AGENT_DEV_WORKFLOW_LOG_PROMPTS=1` を足す(インストーラーは Hook 以外の設定を残す)。
3. **CI**: `.agent-dev-workflow.lock.json` を「テストを実行しない」規則に足す(`ci_changes.py`・テスト・README の表)。足さないと、今後の更新 PR のたびに全件が走る。

## フェーズ

1. **配布元の修正**(案 1): agent-dev-workflow のブランチで修正し、テストを実行する。PR を作る。導入は、そのブランチの checkout から行う(マージはユーザー)。
2. **固有情報の整理**(loreley のブランチ `chore/adopt-agent-dev-workflow`):
   - `CLAUDE_PROJECT.md` を作る。現 `CLAUDE.md` の概要・アーキテクチャ・参照先・開発ルールに加えて、汎用版で消える情報を移す(設計書の版の扱い、`apps/web/`、ポート 9203、`ci-result` と README の「CI」、全 View・API がログイン必須)。
   - 共通の 19 ファイルと `CLAUDE.md` を削除する(`settings.json` は残す)。`e2e-testing.md`・固有 skills・結合テストのスクリプトは残す。
3. **導入**: `install.sh --dry-run` → `install.sh`。`CLAUDE.md` は雛形から作られる。案 2・3 を反映する。`.gitignore` の重複行を整理する(インストーラーが探す行は残す)。
4. **検証**: 配布元との一致、`update.sh --dry-run`、`new-task.sh`・`archive_task.sh -n`、監査 Hook の出力、CI 判定のテスト。
5. **レビュー**: `document-reviewer`(`CLAUDE_PROJECT.md` に情報の欠落がないか。比較基準は `12804d3` の `CLAUDE.md` と各定義)。`ci_changes.py` を変える場合は `code-reviewer` と `test-reviewer`。task-reviewer は、高リスクな変更がないので省略する。
6. **PR**: 両リポジトリの PR を作る。コミット・プッシュ・PR 作成は、このプランの承認に含める。

## リスク

- 新しい定義と Hook は、Claude Code を起動し直すと確実に反映される。認識の確認はユーザーが新しいセッションで行う。
- 戻すときは PR を revert する。
