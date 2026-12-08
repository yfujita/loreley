# 0018 PR レビューの Suggestion への対応

## 実施した作業の概要

0017 の方針どおり、code-implementer が Suggestion 3 件を修正した(2026-12-08)。メインエージェントが README の「誤接続ガード」の節に PID の生存確認を追記し、検証を再実行した。

## 変更したファイル

- `apps/web/tests/real-backend/support/environment.ts`(Suggestion 1): `runnerProcessProblem` を追加。`LORELEY_REAL_BACKEND_RUNNER_PID` が正の整数か、`process.kill(pid, 0)` でプロセスが存在するかを確かめる(ESRCH は停止、EPERM は存在とみなす、それ以外は確かめられないとして停止)。通ったときだけロックの owner を照合する。PID の再利用までは防がないことをコメントに明記
- `scripts/run-admin-real-backend-test.sh`(Suggestion 2): `reject_overriding_playwright_args` を追加。`-c*`・`--config`・`--config=*`・`-j*`・`--workers`・`--workers=*`・`--fully-parallel`・`--pass-with-no-tests`(`=*` の形を含む)を、`parse_common_args` の前(Playwright の確認・ロック・スタックの起動より前)で理由つきで拒否し、`EXIT_USAGE_OR_PREREQUISITE`(1)で終了。`--help` の説明にも追記
- `apps/web/tests/real-backend/admin/opensearch.spec.ts`(Suggestion 3): EP-15 の要求本文が `{ method: 'GET', path: '/_cluster/health' }` を含むこと、応答本文の `number_of_nodes: 1`・`timed_out: false`・`status` が green か yellow であることを追加
- `apps/web/README.md`: 実行の節に使えない引数と理由(実装担当)、「誤接続ガード」の節に PID のプロセスが存在すること(メインエージェント)

## 検証

- 実装担当: lint・format:check・build 成功、`bash -n` 成功、拒否の 11 通り(`--workers=4`・`--workers 4`・`-j 2`・`-j2`・`--fully-parallel`・`-c x.ts`・`-cx.ts`・`--config=x.ts`・`--config x.ts`・`--pass-with-no-tests`・`dashboard --keep -j2`)がロック・コンテナを作らずに終了コード 1。`-g foo --help` などは拒否されない。偽のロックでガードを確認(存在しない PID 99991 → 停止、`12abc` → 停止、生きている PID → 通過)。スモーク 8 passed。
- メインエージェントの再確認: lint・format:check・build 成功。`--workers=4`・`-j2`・`--fully-parallel`・`--config=x.ts`・`--pass-with-no-tests` が rc=1、`-j 2` のエラーメッセージに理由が出る、`-g foo --help` は rc=0。`scripts/run-admin-real-backend-test.sh` で **8 passed**(36.0 秒)、loreley-it のコンテナ・ボリューム・ロックの残りなし。opensearch.spec.ts のステータスの許容値は green・yellow だけ(red は通らない)。

## 判断・設計上の理由

- `it-common.sh` は変えない方針のため、拒否は呼び出し側のスクリプトで `parse_common_args` の前に行う(`--help` と一緒でも拒否が先に効く)。
- `-c*`・`-j*` の連結形もまとめて拒否する(Playwright のコマンドラインは `-j2`・`-cx.ts` を値付きの短いオプションとして解釈する)。spec の絞り込みに使う位置引数は `-` で始まらないので誤って拒否しない。
- PR レビューの Suggestion への対応で、Critical・Important はないため、レビュアーの再レビューは行わず、メインエージェントの検証(上記)で確認した。

## 実装中の出来事

- 実装担当が拒否の確認中、zsh のループで `"--workers 3"` を 1 引数として渡したため拒否に当たらず、スタックを 1 回誤って起動した(実際の使い方では 2 引数になり拒否される)。スクリプトに TERM を送ったが後始末が完了せず、コンテナ・ボリューム・ロック・空の data/ が残ったため、実装担当が自分の起動分として手動で後始末した(他のコンテナには触れていない)。メインエージェントが残りがないことを確認した。

## 未対応事項

- 完全には防げない形: 短いオプションを束ねた形(例 `-xj2`)は通る。`-g` の値が `-c`・`-j` で始まる場合(例 `-g "-job"`)は誤って拒否される。誤拒否を避けるため、これ以上は手を入れない。
- 親のシェルが先に終了して標準出力のパイプが閉じると、`it-common.sh` の後始末が完了しないことがある(上の出来事で観測。原因は未確認)。既存の結合テストの基盤の挙動で、今回の範囲外。必要なら別 Issue にする。
- 0015・0016 の未解決事項(新 CI ジョブの運用ルール、「1 MiB 超の 413」の食い違い、`shellcheck` 未実行)は変わらない。
- 次: コミット・push し、PR の CI(`ci-result`)を確かめる。

## 追記: CI の結果

- コミット `b252ebd` の CI(run 47983639155)は `ci-result`・`admin-real-backend` を含めて成功した。タスクを再び完了(done)とする。
