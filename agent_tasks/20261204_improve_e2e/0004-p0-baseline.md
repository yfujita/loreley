# 0004 P0: 再編前の基準取得

日付: 2026-12-04

## 実施内容

プラン(0002 + 0003)の承認を受け、P0 を実施した。確認点 1〜5 は、ユーザーの「プランを承認する」を受け、プランに含まれる推奨案のまま進める(別途の個別回答はなし)。

- タスク専用のローカルブランチ `improve-e2e-structure` を `main` から作成(コミット・push なし)
- BASE SHA: `d2681dca964a06f8c2833eb319388694b62a0ef1`(`main`。作業ツリーの未追跡は `agent_tasks/20261204_improve_e2e/` のみで、`apps/web` に未コミット変更なし)
- ポート 15173 は空き(`lsof` で確認)。`playwright test --list` は webServer・globalSetup を起動しない(2.5秒で完了。stderr は空)

## 基準値

| 項目 | 値 |
| --- | --- |
| E2E(`npx playwright test --list`) | **729 tests in 13 files** |
| 正規化済み一覧(`describe 階層 › テスト名`、sort のみ・重複保持)の行数 | 729 |
| `sha256`(`e2e-titles-before.txt`) | `0a8d8c66934736110f3d8f0c44e8db233b0cd1f39c86fe157679d0be20fa7586` |
| Vitest(`npm run test`) | **Test Files 190 passed / Tests 3151 passed**(約152秒) |
| typecheck / lint / format:check | すべて exit 0(既存の問題なし) |

ファイルごとの E2E 件数: apiClient 14 / crossCutting 209 / dashboard 39 / documents 60 / documentsFetching 16 / jobs 139 / mockApi 9 / opensearch 51 / opensearchRequest 11 / shell 59 / smoke 6 / sourceForm 28 / sources 88。

- jobs 139・sources 88・documents 60 は 0002 の静的集計と一致した(4.3 の表の補正は不要)。
- 生データ(scratchpad): `/private/tmp/claude-501/s/980929213956/scratchpad/e2e-list-before.txt`、`e2e-titles-before.txt`。正規化コマンド: `grep ' › ' list | sed -E 's/^.*\.spec\.ts:[0-9]+:[0-9]+ › //' | LC_ALL=C sort`(`sort -u` は使わない)。
- セッションをまたいで消えた場合は、BASE の `git worktree` で `--list` を取り直す。

## 補正(0003 から再掲)

- `smoke.spec.ts` 6件の移動先は `admin/smoke/` に1件、`infrastructure/` に5件(タイムゾーン1 + 「未モックの /api/ の検出」4)。

## 変更したファイル

- なし(ブランチ作成のみ。コード・設定・文書は未変更)

## 未対応事項・次のアクション

- P1(support の振り分け)・P2(spec の移動)・P3(jobs / sources / documents の分割)を code-implementer に依頼する(フェーズごとに検証結果を報告させる)
- 依頼文に含める: タスク名、読むファイル(STATUS.md・0000〜0003)、`/bin/rm -f`・`/bin/cp -f`、移動は `git mv`、作業記録と STATUS.md を書かない、E2E は1本ずつ、終了時にプロセス残りを `ps` で確認、スクリプトは scratchpad に置く
