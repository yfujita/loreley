# 0007 P5 指摘の修正と再レビュー

作成日: 2026-12-04

## 実施した作業の概要

`0006` の指摘を修正し、`code-reviewer`(先)→ `test-reviewer`(後)の順で再レビューした(変異確認と並列にしない)。再レビューの完了条件(Critical・Important の解消)を満たした。

## 1. 指摘の修正(code-implementer)

`0006` の依頼 1〜12 に対応した(13 は方針どおり対応しない)。

- テスト追加: `fullmatch` の誤爆(`README.mdx`、`scripts/new-task.sh.bak` など)、和集合の順序非依存(順序入れ替え + 全順列)、`ci_result` の異常系、`format_outputs` の非対称な値、`main` のフォールバック、`ci_e2e_report` の既定値など
- 新規 `.github/scripts/test_ci_workflow.py`: ci.yml の `needs` と `EXPECTED_JOBS` の一致、シャード数の整合、全 matrix の `fail-fast: false`、トップレベルの `permissions: contents: read`、`pull_request_target` の不使用、全 `uses:` の SHA 固定、`changes` の outputs の一致
- 本体の小修正:
  - `ci_changes.py`: git 出力を bytes で受けて UTF-8 で厳密にデコード。失敗は `ChangeDetectionError` に変換して全件実行に倒す(`surrogateescape` は後続の `print`・`GITHUB_OUTPUT` への書き込みで結局落ちるため採用しない)。git diff の失敗時は stderr の先頭行(空白を正規化)を `reason` に含める
  - `ci_e2e_report.py`: 実行されたテスト(expected + unexpected + flaky)が 0 件なら失敗にする(skipped は数えない。blob が揃っていても何も確かめていない状態を成功にしないため)
  - `ci_result.py`: Step Summary の `reason` をコードスパンにする
  - `ci.yml`: `--shard=${{ matrix.shard }}/${{ strategy.job-total }}`、concurrency のグループ名に `github.workflow` を追加
- 実装者による変異確認: `fullmatch`→`match`(6 件失敗)、`Selection.union` の 5 フィールド上書き(すべて失敗)、ci.yml の 5 変異(すべて検出)

## 2. code-reviewer 再レビュー(Critical 0・Important 0)

前回の結論を前提にせず、変異のない現在の版を全文読み直した。1 回目の指摘 (7)〜(12) はすべて対応済み。観点別(セキュリティ、品質ゲート、concurrency、変更検知、E2E・IT、Python 3.12 互換、スコープ)に指摘なし。

指摘と対応(メインエージェントが直接修正し、129 件の成功と ruff の指摘なしを確認):
- Suggestion: `test_ci_workflow.py` のジョブ ID の正規表現が `[a-z0-9-]+` で狭い(`_`・大文字を含むジョブが見落とされ、ゲートから外れても検出できない)→ `[A-Za-z_][A-Za-z0-9_-]*` に広げた
- Suggestion: ジョブ単位の `permissions:` を検査していない → `test_no_job_overrides_permissions` を追加。`web` ジョブに `permissions: write-all` を一時的に足すと失敗することを確認し、復元して `diff` 一致を確認
- Nitpick: 0 件の失敗メッセージが blob 欠損時と矛盾する → 括弧書きを「(何も確かめていない)」に変更
- Nitpick: `flaky_count` の想定外の値を Summary にそのまま出す → コードスパン化

## 3. test-reviewer 再レビュー(Critical 0・Important 0)

変異 273 件(`ci_changes.py` 108、`ci_result.py` 42、`ci_e2e_report.py` 42、`ci.yml` 81)を自分で実施。1 回目の Important 2 件(`fullmatch`、和集合の順序依存)は解消。Suggestion のうち 1 回目のものも、ほぼすべて検出される。129 件は Python 3.10〜3.13 で成功(3.12 でも確認)。

復元の確認: 4 ファイルとも backup と `diff` が一致し、129 件成功、`__pycache__`・プロセスの残りなし(メインエージェントも再確認し、actionlint 指摘なしを確認)。

### 残った Suggestion と対応方針
| 指摘 | 対応 |
| --- | --- |
| S1 ci.yml の品質ゲート配線(`ci-result` の `if: always()`、`name`、`continue-on-error` なし、`NEEDS_JSON`、トリガー、`fetch-depth: 0` など)が単体テストの対象外。現状は P7 の実 Runner 検証だけが防御 | **採用**(完了条件 8・9 と必須チェック名の固定に直結) |
| S2 `--shard` の分子、ci.yml と `ci_e2e_report.py` の出力名(`upload_html`、`flaky_count`)の契約が未検証 | **採用** |
| S3 `ci_e2e_report` の `::error::` と Summary の問題節が未検証 | **採用** |
| S4 SHA の境界(先頭が 0 の SHA、余分な文字)が未検証 | **採用** |
| S5 ジョブ見出しにコメントが付くと読み取れない | **採用** |
| Nitpick: `.` のエスケープ、単一引用符、Summary の不要ジョブ一覧・flaky 不正値の `_code_span` | **安いものだけ採用** |

テストの追加のみで、本体・ci.yml は変更しない。Suggestion レベルなので、追加後の再レビューは省略し、最終のタスクレビューで確認する(理由: 変更がテストの追加だけで、実装者が変異確認で検出を実測するため)。

## 未対応事項

- S1〜S5・Nitpick の実施(code-implementer 実施中。完了後に本記録へ追記する新規の作業記録を残す)
- README への申し送り(P6): CODEOWNERS で `.github/**` のレビューを必須にする運用、`[skip ci]`・コンフリクト・`merge_group` で `ci-result` が報告されない経路、成果物の名前、`--shard` と `E2E_EXPECTED_SHARDS` の関係、E2E 0 件を失敗にする仕様(将来、環境に応じた一括 skip を入れるなら見直す)
- P7 の実 Runner で確認する点: 「失敗したジョブだけを再実行」したときの `strategy.job-total` と blob の上書き、download-artifact で一致する成果物が 0 個のときの挙動、IT が timeout したときのログのアップロード、4 シャードが同時にブラウザのキャッシュを保存するときの競合、Python 3.12(`ubuntu-24.04` の既定)での `ci-scripts`

## 次にやること

- code-implementer の完了後、検証(件数、3.12、ruff、復元の確認)を再実行して `0008` に記録する
- P6(文書とエージェント向けルールの更新)に進む
