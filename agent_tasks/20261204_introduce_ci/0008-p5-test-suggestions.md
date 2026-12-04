# 0008 P5 テストの Suggestion 対応(P5 完了)

作成日: 2026-12-04

## 実施した作業の概要

`0007` の方針どおり、test-reviewer の Suggestion S1〜S5 と Nitpick(安いもの)を、code-implementer がテストの追加で対応した。本体(`ci_changes.py`・`ci_result.py`・`ci_e2e_report.py`)と `ci.yml` は変更していない。これで P5(コードレビュー)を完了とする。

## 変更したファイル(すべて `.github/scripts/`)

- `test_ci_workflow.py`: 品質ゲートの配線(`QualityGateTest`)、トリガー(`TriggerTest`)、changes ジョブの配線、出力名の契約(`StepOutputContractTest`)、e2e-report の入出力パス(`E2eReportPathsTest`)、ジョブ見出しの読み取り(コメント付き見出しに対応)を追加
- `test_ci_changes.py`: `.` が任意の 1 文字として扱われない変異の検出、SHA の境界(`CommitShaBoundaryTest`)を追加
- `test_ci_e2e_report.py`: `run_main` が stderr も返すようにし、`::error::` と Summary の「問題」節を検証
- `test_ci_result.py`: 「不要と判断されたジョブ」の一覧の中身、flaky の不正値のコードスパン化を検証

## 指摘ごとの対応

| 指摘 | 対応 |
| --- | --- |
| S1 ci.yml の品質ゲート配線 | `ci-result` の `name`、`if: always()`(`!cancelled()` は不可)、`continue-on-error` がないこと、`NEEDS_JSON`、`ci_result.py` の実行、トリガー 4 種(`pull_request` に `paths`・`branches` なし)、`fetch-depth: 0`、cron が `15 17 * * *` の 1 件 |
| S2 shard の分子と出力名の契約 | `--shard=${{ matrix.shard }}/`、`steps.*.outputs.*` が各スクリプトの出力キーに含まれること、`flaky_count` の契約、`E2E_BLOB_DIR`・`E2E_REPORT_JSON`・HTML の出力先の一致 |
| S3 `ci_e2e_report` の `::error::` と Summary | 欠損・0 件・重複・不正な `E2E_EXPECTED_SHARDS`・成功時で検証 |
| S4 SHA の境界 | 先頭が 0 の SHA、64 桁、全 0 の 64 桁、余分な文字・39/41/63/65 桁・改行・大文字の拒否 |
| S5 ジョブ見出し | コメント付き見出しを読めるようにし、テストを追加 |
| Nitpick | `.` のエスケープ(`aclaude/x.py` など)、単一引用符、不要ジョブの一覧・flaky 不正値のコードスパン |

見送り: `.github/.*` の `.` の変異は、どの規則にも当たらないパスも全件実行になるため、区別できない(等価変異)。

## 検証(実装者の実施に加え、メインエージェントが再実行して確認)

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s .github/scripts`: 156 件成功(Python 3.13.4 と 3.12)
- ruff(`apps/api` の設定を借用): check・format ともに指摘なし
- actionlint 1.7.12: `ci.yml` に指摘なし
- 実装者の変異確認: 26 件(ci.yml 13、ci_changes 8、ci_e2e_report 3、ci_result 2、テスト側 1)をすべて検出
- 復元の確認: 本体 3 ファイルと `ci.yml` は、変異確認用の backup と一致し、レビュー済み(`0007` 時点)の版からも変更なし(`diff`)。`__pycache__`・プロセスの残りなし
- テスト 129 → 156 件

## P5 の総括

- code-reviewer: 1 回目 Critical 0・Important 0、再レビューも Critical 0・Important 0
- test-reviewer: 1 回目 Important 2 → 修正 → 再レビューで Critical 0・Important 0。Suggestion は本記録のとおり対応
- 今回のテスト追加(Suggestion レベル)の再レビューは省略した。理由: テストの追加だけで、実装者が 26 件の変異で検出を実測し、本体は変更していない。最終のタスクレビュー(task-reviewer)で確認する。

## 未対応事項

- README への申し送り(P6): CODEOWNERS で `.github/**` のレビューを必須にする運用(CODEOWNERS ファイルを追加するかはユーザーに確認)、`[skip ci]`・コンフリクト・`merge_group` で `ci-result` が報告されない経路、成果物の名前、`--shard` と `E2E_EXPECTED_SHARDS` の関係、E2E 0 件を失敗にする仕様
- P7 の実 Runner での確認事項は `0007` のとおり

## 次にやること

- P6(README・エージェント向けルールの更新)を document-writer に依頼し、document-reviewer でレビューする。
