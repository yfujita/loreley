# 0006 P5 コードレビュー(1 回目)

作成日: 2026-12-04

## 実施した作業の概要

`code-reviewer` と `test-reviewer` を並列で起動してレビューした。比較基準は `ca30f2c9fdf9048d1f868708b73eed7ee56cfa5b`。対象は `.github/workflows/ci.yml`、`.github/scripts/*`、`apps/web/playwright.config.ts`、`apps/web/.gitignore`、`.gitignore`。

## 進め方の問題(教訓)

2 つのレビュアーを並列にしたため、`test-reviewer` の変異確認が本体スクリプトを書き換えている最中に、`code-reviewer` が同じファイルを読んだ。`code-reviewer` の `unittest` も、変異の影響で 1 件・15 件が失敗した。`code-reviewer` は、読んだスクリプトを「整合性から元の版と判断した」と報告している。
- 対応: `test-reviewer` の完了後、3 つのスクリプトが backup と完全に一致することを `diff` で確認し、95 件の成功を再実行で確認した。
- 今後: 変異確認を行う `test-reviewer` は、`code-reviewer` と**並列にしない**(`code-reviewer` を先に実施する)。修正後の再レビューも、この順序にする。

## 結果

### code-reviewer(Critical 0・Important 0)
セキュリティ、品質ゲート、concurrency、変更検知、E2E・IT ジョブ、Python 3.12 互換、スコープは指摘なし。

| 区分 | 内容 | 対応 |
| --- | --- | --- |
| Suggestion | git の出力が UTF-8 でないと `changes` が異常終了する(`ci_changes.py:224`) | 修正(依頼 7) |
| Suggestion | git diff の失敗理由(stderr)がログに残らない(`ci_changes.py:227`) | 修正(依頼 8) |
| Suggestion | PR が `.github/**` を書き換えれば品質ゲートを通せる。CODEOWNERS で `.github/**` のレビューを必須にする運用を README に書く | P6 の README に記載 |
| Suggestion | `ci-result` が報告されない経路(`[skip ci]`、コンフリクト、将来の `merge_group`)を README に書く | P6 の README に記載 |
| Nitpick | `--shard=…/4` の直書きを `strategy.job-total` にする | 修正(依頼 10) |
| Nitpick | concurrency のグループ名に `github.workflow` を入れる | 修正(依頼 11) |
| Nitpick | Step Summary にファイル名がそのまま入る | 修正(依頼 12) |

### test-reviewer(Critical 0・Important 2)
変異 99 件のうち約 80 件を検出、生存 19 件(実質的な穴は 2 つ)。95 件は Python 3.12・3.13.4 の両方で成功。

| 区分 | 内容 | 対応 |
| --- | --- | --- |
| Important | `fullmatch` を `match` にしても全テストが通る(末尾が `.*` でない規則の誤爆が未検証) | テスト追加(依頼 1) |
| Important | 和集合のテストが順序依存。後ろのファイルが前のフラグを上書きしても検出できない | テスト追加(依頼 2) |
| Suggestion | 不要なジョブが cancelled のケースがない。空の `all(...)` による無意味なアサーション | テスト追加(依頼 3) |
| Suggestion | `format_outputs` が全 true・全 false でしか検証されていない。`main` のフォールバック経路が未検証 | テスト追加(依頼 4) |
| Suggestion | `ci.yml` と `EXPECTED_JOBS` の同期を検証するテストがない(ジョブの追加時にゲートから黙って外れる) | 同期テストを新規追加(依頼 6) |
| Suggestion | E2E の合計が 0 件でも成功になる | 0 件を失敗にする(依頼 9) |
| Nitpick | `GITHUB_OUTPUT` なしの `main`、`E2E_BLOB_DIR` の既定値、`::error::` 出力、判定理由の Summary 表示が未検証 | テスト追加(依頼 3・5) |
| Nitpick | 日本語メッセージ全文への依存、型注釈 | 対応しない(理由: 意図が分かる範囲の文言で、直す価値より変更量が大きい) |

生存した変異のうち、等価変異(M1、R6、R21、R23、E10)と、実害のないもの(M40: `tests/integration/web/` は存在しない)は対応しない。

## 判断

- Critical・Important をすべて解消するまでレビューフェーズを完了にしない。修正後に、`code-reviewer`(先)→ `test-reviewer`(後。M4・M14・M15・M18・M19 の変異を再確認)の順で再レビューする。
- E2E の合計 0 件を失敗にする(依頼 9)のは、テスト検出の破損を見逃さないため。完了条件 2「件数が `--list` と一致」は P7 の確認でも見る。

## 未対応事項

- 修正の実施と再レビュー(次の作業)
- README への申し送り(CODEOWNERS、`[skip ci]`・コンフリクト・`merge_group` の注意、成果物の名前、`--shard` と `E2E_EXPECTED_SHARDS` の関係)を P6 で記載する
- CODEOWNERS ファイルの追加は、要件にない機能なので今回は作らず、README に運用として書くだけにするかを P6 で判断する(ユーザーに確認)

## 次にやること

- code-implementer の修正が完了したら、検証を再実行し、`code-reviewer` → `test-reviewer` の順で再レビューする。
