# 0005 フェーズ 1・2: 実行環境とテスト 1、スキップと所要時間の実機検証

## 実施した作業の概要

code-implementer がフェーズ 1(実行環境とテスト 1)を実装・検証し、フェーズ 2(実機検証)を行った(2026-12-08)。macOS でも権限 000 のファイルでスキップを作れたため、**ゲート G1 は不要**。

## 変更したファイル(すべて新規)

- `tests/integration/admin-real-backend/compose.test.yaml`(スモーク専用の上書き設定)
- `scripts/run-admin-real-backend-test.sh`(`it-common.sh` を流用。実行権限あり)
- `apps/web/tests/real-backend/playwright.config.ts`
- `apps/web/tests/real-backend/support/environment.ts`(環境変数の読み取りと誤接続ガード。プランにないファイル)
- `apps/web/tests/real-backend/support/realBackendTest.ts`(`pageerror` の収集、worker スコープの `adminApi`)
- `apps/web/tests/real-backend/support/adminApi.ts`(骨組み。EP-13 のみ)
- `apps/web/tests/real-backend/admin/dashboard.spec.ts`(テスト 1)

## フェーズ 1 の検証

| 検証 | 結果 |
| --- | --- |
| `bash -n` / `--help` | OK / 終了コード 0 |
| `shellcheck` | 未実行(未インストール) |
| 環境変数なしで `--list` | 終了コード 1。スクリプトから実行するよう案内し、不足する環境変数を表示 |
| ガードの条件別確認 | 接続先違い・文書ディレクトリ違い・ロックなし・ロック保持者が別スクリプト、のそれぞれで停止。正しい保持者のときだけ通過 |
| `apps/web` の lint / format:check / build / test | すべて成功(test は 190 files / 3193 tests) |
| スクリプト通し実行 | 終了コード 0、テスト 1 が 1 passed。所要 219 秒(web イメージのビルドを含む)。終了後にコンテナ・ボリューム・`data/`・ロックが残らない |
| モック E2E の `--list` | 729 tests in 35 files(フェーズ 0 と同じ) |

メインエージェントの再確認: lint・format:check・build が成功、`--list` 729 件、loreley-it のコンテナ・ボリューム・ロックなし。`results/`・`test-results/`・`playwright-report/` は gitignore 済み(`git check-ignore` で確認)。

## フェーズ 2 の実測

- 環境: Docker Desktop 4.6.0(Engine 20.10.13、compose v2.3.3)、ファイル共有は gRPC FUSE。
- 権限 000 のファイルはコンテナ内で root:root `----------` に見え、uid 10001 の Crawler が読むと EPERM。`fetch_permission_denied` に分類される。
- EP-10(5 回とも同じ): `partially_succeeded`、`enumerated 5`・`created 3`・`skipped 1`・`oversize 1`・`error 1`(他 0)。
- EP-11: `tab_counts` = skipped 1・extract_failed 1・oversize 1・summary_pending 0、`document_count` 3。
  - スキップ行: `locked.md`、`stage=fetch`、`fetch_permission_denied`、`attempts=1`、`existence=new`、`last_job_id` あり
  - 抽出失敗行: `broken.pdf`、`application/pdf`、`size=22`
  - 上限超過行: `big.txt`、`detected_by=crawler`、**`size=null`**
- 所要時間: クロール起動から終端まで 2.8〜4.1 秒。終端から EP-11・EP-02 への反映は初回確認で反映済み(0.1 秒未満)。別ジョブの後ろに並んだ場合も待ち約 3 秒+実行 2.5 秒。J2 の自動更新間隔は 10 秒。

## 判断・設計上の理由(プランからの変更)

1. ガードを `support/environment.ts` に分けた。設定ファイルと fixture の両方が使い、設定ファイルが `test.extend` を含むモジュールを import しないため。
2. I-3 のガードを強めた。スクリプトが `LORELEY_REAL_BACKEND_RUNNER_PID=$$` を付け、設定はロックの owner が `pid=<その PID>` かつ `script=run-admin-real-backend-test` であることまで確かめる。ロックの存在だけでは、API 結合テストの実行中に通ってしまうため。
3. Playwright は関数 `run_playwright` で起動し、`pytest_cmd=(run_playwright)` とした(`it-common.sh` は変えない)。ログの「テストを実行します:」に関数名しか出ない(許容)。
4. compose の上書き設定に Indexer の削除の走査間隔は入れない(既定値のまま。ロック保持時間を観測しないため)。
5. 待ち時間の値を確定する(実測に基づく):
   - compose: Crawler のポーリング間隔 2 秒、走査間隔 1 秒、ポーリング上限 120 秒(初期値のまま)
   - ジョブの終了待ちの上限 60 秒、反映待ちの上限 10 秒
   - `crawledSource` の timeout 120 秒(0003 の目安 180 秒から短縮)
   - テスト 3 の UI 待ち 60 秒・`test.setTimeout(150_000)`、通常のテスト 90 秒(プランのまま)

## プランへの影響(フェーズ 3・5 への申し送り)

- **テスト 5 の期待値を修正する**: 上限超過行(`detected_by=crawler`)は EP-11 で `size=null`。プランの「サイズ 70,000」は誤り。null のときの画面表示を根拠の文書と既存のモック E2E で確かめて期待値にする。
- EP-02 の文書数は `index.document_count`(最上位ではない)。EP-11 は最上位に `document_count`。EP-11 は `tab` が必須(ないと 400)。
- **0003 の S-1 の成果物の説明を修正する**: `results/` は毎回作られ、中身は Playwright の出力ログ(`pytest-*.log`)。compose の診断ログ(`compose ps`・`logs`)はスクリプトの標準出力に出る(CI では `tee` するログに含まれる)。アップロードは `if: always()` のまま、中身の説明を合わせる。
- web の Docker ビルドの型検査は `tests/` も対象。`real-backend` の型エラーはスタックの起動失敗(終了コード 10)になる。

## 未対応事項・次にやること

- CI(Linux)でスキップを作れるかは PR で確定する(Linux の bind mount では EACCES になる見込み)。
- `shellcheck` 未実行。
- 次: フェーズ 3・4(fixture とテスト 2〜8)と、並行してフェーズ 5(CI)を code-implementer に依頼する。
