# 0013 P9・P10 マージと Ruleset の確認

作成日: 2026-12-04

## 実施した作業の概要

- `bb2bb56`(P8 の README 更新)を、ユーザーの確認を得て push した。PR #63 の CI は全ジョブ成功(`ci-result` 成功、`CLEAN`)。
- ユーザーの確認を得て、PR #63 を draft から ready にした(`gh pr ready 63`)。
- ユーザーが PR #63 を squash でマージした(`eeb5a9e`。マージ時刻 2026-12-04T13:55Z)。エージェントはマージしていない。
- ユーザーが Ruleset `protect_main` を設定した(2 回に分けて更新)。読み取りだけの `gh api` で確認した。
- ユーザーの確認を得て、手動実行と、#15 の検証 PR(#67)を実施した。
- 検証用 PR #67 は、マージせずにクローズし、ブランチを削除した。マージ済みの `feature/56-introduce-ci` も、リモートとローカルで削除した。

## 訂正(`0012` の記述)

`0012` に「`.md` だけの変更なので、CI は `ci-result` だけが実行される想定」と書いたが、誤りだった。`pull_request` の差分は main との比較なので、PR に `.github/` を含む間は、`.md` だけの push でも全件実行になる(`bb2bb56` の実行で、全ジョブが動いた)。仕様どおりの動作で、`ci_changes.py` の不具合ではない。

## 確認結果

### main での実行
- `main` への push(`eeb5a9e`、run 47348516208): 全 16 ジョブが成功し、`ci-result` も成功。理由は「全件実行: .github/ の変更」。
- 手動実行(`workflow_dispatch`、run 47352520657): 全 16 ジョブが成功。`changes` の理由は「全件実行: workflow_dispatch は変更検知をしない」。

### Ruleset `protect_main`(id 27522007。`gh api repos/yfujita/loreley/rules/branches/main` で `main` に効いている実効ルールを確認)
- 対象: `refs/heads/main`、`enforcement: active`、Bypass なし
- ルール: `deletion`、`non_fast_forward`、`required_status_checks`(`ci-result`、`integration_id` 15368 = GitHub Actions、`strict_required_status_checks_policy: true`)、`pull_request`(必要な承認数 0、マージ方法は merge・squash・rebase を許可)

### 完了条件 #12〜#15
| 条件 | 結果 |
| --- | --- |
| #12 Ruleset が有効 | OK(`protect_main`、active) |
| #13 `ci-result` が必須で GitHub Actions に限定 | OK(`integration_id` 15368、`strict` も有効) |
| #14 `main` への直接 push 禁止・PR 必須 | OK(`pull_request` ルールあり、Bypass なし)。直接 push の拒否そのものは、危険なので試していない。ルールの設定で確認した |
| #15 失敗する CI のままではマージできない | OK。検証 PR #67(main が base、crawler の単体テストを意図的に失敗)で、`ci-result` が failure、PR の `mergeStateStatus` が `BLOCKED`。draft による `BLOCKED` と切り分けるため、一時的に ready にして `BLOCKED` を確認し、すぐ draft に戻した。マージはしていない |

## 判断

- 必要な承認数は 0 のまま(単独運用では、作成者が自分の PR を承認できないため。README のとおり)。
- 初回の定期実行(2:15 JST)の確認は、翌日以降になる。これは完了を妨げない(完了条件のうち、実行を待つ必要があるのはこれだけ)。

## 未対応事項

- task-reviewer によるタスク全体のレビュー(これから)
- 初回の定期実行の確認(`gh run list --event schedule`。2026-12-05 2:15 JST 以降)
- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md:18` の古い記述(ユーザー判断待ち)
- 実 Runner で未確認の点(`0011`): 失敗したジョブだけの再実行、IT の timeout 時のログ、必須チェックが Pending のままになる経路、通知の宛先、Bypass の名称、候補検索、skip キーワード
- README の依存関係の表と `ci_changes.py` の同期は人手のまま

## 次にやること

- task-reviewer でタスク全体をレビューする。指摘が出たら、該当する工程に戻す。
- 記録だけの docs PR を main に出す(ユーザーの確認後)。
