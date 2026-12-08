# 0017 PR #105 の外部レビュー結果と対応方針

## 実施した作業の概要

ユーザーから共有された PR #105 のレビュー結果(93/100、マージ可。Critical 0・Important 0・Suggestion 3・Nitpick 1)を、コードと突き合わせて確認した(2026-12-08)。Suggestion 3 件は妥当と判断して対応する。Nitpick は対応しない。追加の指示として、プランを作り直さずに対応する(task-workflow「途中の追加指示」の軽微なもの)。

## 指摘の確認結果と対応方針

### Suggestion 1: 誤接続ガードで PID の生存確認も行う(妥当・対応)

- 確認: `apps/web/tests/real-backend/support/environment.ts` の `lockOwnerProblem` は、ロックの owner の `pid=` と `script=` の一致だけを見ている。スクリプトが強制終了(SIGKILL など)するとロックが残り、同じ PID の値を持つ環境変数があればスクリプトの実行中でなくても通る。
- 対応: `LORELEY_REAL_BACKEND_RUNNER_PID` が正の整数であることを検証し、`process.kill(pid, 0)` で生存を確かめる(ESRCH なら停止。EPERM は存在するとみなす)。PID の再利用までは防がない(コメントに明記)。

### Suggestion 2: Playwright に渡す引数による実行条件の上書きを制限する(妥当・対応)

- 確認: `scripts/run-admin-real-backend-test.sh` は、`--keep`・`-h` 以外の引数をすべて Playwright に渡す(`it-common.sh` の `parse_common_args`)。`--workers`・`-j`・`--fully-parallel`・`-c`/`--config`・`--pass-with-no-tests` で、直列実行・専用設定・「テストが実行されたこと」の前提を崩せる。
- 対応: スクリプトで、`it-common.sh` に渡す前にこれらの引数(`--opt=値` の形を含む)を拒否し、利用方法の誤りの終了コードで止める。`apps/web/README.md` の実行の節に、使えない引数と理由を書く。`it-common.sh` は変えない。

### Suggestion 3: OpenSearch へのリクエスト送信の検証を強める(妥当・対応)

- 確認: `apps/web/tests/real-backend/admin/opensearch.spec.ts` のリクエスト送信は、EP-15 の応答の `status`・`truncated` と本文の `cluster_name` だけを確かめる。別のパス(例 `/_cluster/stats`)に送っていても通り得る。
- 対応: 送った EP-15 の要求本文の method・path(`GET`・`/_cluster/health`)を確かめ、応答本文に `status`(green か yellow)・`number_of_nodes: 1`・`timed_out: false` を加える。

### Nitpick 1: it-common.sh に pytest 固有の名前が残る(対応しない)

- 0002・0015 で許容と判断済み。既存の結合テストへの影響範囲を広げないため、今回は変えない(レビューも「今回対応する必要はない」)。

## 未対応事項・次にやること

- code-implementer に修正を依頼し、メインエージェントが検証(lint・build・ガードの確認・引数の拒否の確認・スモーク 8 件)する。PR に push し、CI(`ci-result`)を確かめる。
