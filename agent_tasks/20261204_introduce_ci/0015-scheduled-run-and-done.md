# 0015 初回の定期実行の確認とタスクの完了

作成日: 2026-12-05

## 実施した作業の概要

初回の定期実行(`schedule`)を、`gh run list --event schedule` と `gh run view`(読み取りのみ)で確認した。あわせて、完了条件 #7 後半の確認結果(PR #68)を記録する。

## 結果

### 完了条件 #9 後半(定期実行)
- run 47385609088(`schedule`、`main` の 889aa5b)。2026-12-04T17:18:42Z(2026-12-05 2:18 JST)に起動した。cron の指定(17:15Z)より 3 分遅れた(GitHub の定期実行は、混雑で遅れることがある)。
- `changes` の判定理由は「全件実行: schedule は変更検知をしない」。全 16 ジョブが成功し、`ci-result` も成功した。壁時計は 8 分 14 秒。
- 件数は、PR #63・main の push・手動実行と同じで、減っていない。E2E は 183・182・182・182(計 729)、vitest は 190 ファイル・3151、pytest は indexer 2119・api 3941・crawler 3396、IT は 40・17・41。失敗・skip はなし。
- 成果物は `blob-report-shard-*` の 4 つだけ(全成功なので `playwright-report` は保存されない)。

### 完了条件 #7 後半(main を base にした docs のみの PR)
- PR #68(docs と作業記録だけ)の run 47355423119 で、`changes` と `ci-result` だけが動いて成功し、ほかの 7 ジョブは skipped だった。Ruleset の下で `mergeStateStatus` は `CLEAN` で、ユーザーが squash でマージした(`889aa5b`)。
- マージ後の `main` への push(run 47358991767)も、`changes` と `ci-result` だけが動いて成功した。

### 完了条件の総括
#1〜#15 をすべて確認した(`0014` の 13 項目 + 上の 2 項目)。task-reviewer は Critical 0・Important 0(`0014`)。

## 未対応事項(完了後も残るもの)

- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md:18` の古い記述(「CI での全件実行の方針は #56 で検討する」)。範囲外。新版を作るかは、ユーザー判断
- CODEOWNERS を導入するか(任意。単独運用では推奨しない)。ユーザー判断
- 実 Runner で未確認の点(`0011`・`0013`): 失敗ジョブだけの再実行、IT の timeout 時のログ保存、必須チェックが Pending のままになる経路、通知の宛先、Bypass の名称、候補検索、skip キーワード。README に、推論または未確認と明記している
- README の依存関係の表と `ci_changes.py` の同期は人手のまま
- シャード数(4)・timeout は、定期実行の実績が貯まったら見直す(全件 4 回の壁時計は 8 分 04 秒〜8 分 37 秒)
- 別 Issue で扱う: E2E の flaky の修正(CI では `retries: 2` で吸収し、件数は Step Summary に出る)

## 次にやること

- なし(タスク完了)。この記録の PR は、ユーザーがマージする。
