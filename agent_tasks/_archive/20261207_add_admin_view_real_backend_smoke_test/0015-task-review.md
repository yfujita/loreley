# 0015 タスクレビューと対応

## 実施した作業の概要

task-reviewer でタスク全体をレビューした(2026-12-08)。総評は「軽微な修正で完了できる」。要件(0000)と確定要件(0001)はすべて満たしており、プラン(0002・0003)からの変更はすべて理由つきで記録されている。指摘は Important 1・Suggestion 2・Nitpick 3。すべて対応した(対応内容は下記)。

## 指摘と対応

| 重要度 | 指摘 | 対応 |
| --- | --- | --- |
| Important | `apps/web/README.md` のテスト一覧の `crawl.spec.ts` の行に、0012 でテスト名から外した「J2 の自動更新で」が残っている | 「S2 からクロールを起動し、J2 で「成功」になる。S2 の直近のジョブも成功になる」に修正。`format:check` 成功 |
| Suggestion | STATUS.md の次のアクション 1 が実施済み、最新の HEAD の CI 結果が未記録 | 本記録と STATUS.md を更新。修正をコミット・push した後の最新の HEAD の CI で `ci-result` の成功を確かめる |
| Suggestion | 最新の作業記録に未解決事項がまとまっていない | 下の「未解決事項」に記載 |
| Nitpick | PR #105 の本文が古い(test-reviewer の変異は 7 種類。CI で確かめることは確認済み) | PR の本文を更新する(変異 7 種類、CI の確認結果を追記) |
| Nitpick | README のスキップの説明に Linux で確認したことがない | `apps/web/README.md` に「macOS の Docker Desktop(gRPC FUSE)と Linux(CI の GitHub Actions)の両方で確認済み」と追記 |
| Nitpick | テスト 1 の期待値(任意の 3 つが「未設定」)の確定の根拠が未記録 | 根拠: スモークのスタックは任意のコンポーネント(opensearch-dashboards・embedding・llm)を起動・設定しないため、dashboard-v0.1 の状態表(`docs/v0.x/ui-design/admin/dashboard-v0.1.md:109`)と dashboard-v0.2(`:38`)の「未設定」=「設定されていません(任意)。」が表示される。0002 の「未設定か非表示」のうち、実装が表示する「未設定」に確定した |

## 変更したファイル

- `apps/web/README.md`(テスト一覧の 3 行目、スキップを作る仕組みの説明)

## 完了チェックリスト(task-reviewer の判定と対応後)

- プランの作業記録とユーザー承認: ○(0002+0003。承認は 0004)
- すべての作業に作業記録: ○(0001〜0015)
- プランで指定されたレビュー: ○(code-reviewer・test-reviewer は 0011〜0013、web-ui-reviewer は省略理由が 0002、task-reviewer は本記録)
- 未対応事項を最新の作業記録に書いている: ○(本記録)
- STATUS.md と最新の作業記録の一致: ○(本記録と同時に更新)
- PR の CI(`ci-result`)の成功: 修正のコミット後の最新の HEAD の run で確かめる(初回の run 47968888451 は全ジョブ成功)

## 未解決事項

- 新 CI ジョブ `admin-real-backend` が不安定になった場合の運用ルール(定期実行だけに切り替えるか)は未決。必要になったときにユーザーが判断する。初回の CI では flaky 0 件。
- 要件定義(0000)の「1 MiB 超の 413」は実装と食い違う(api は本文 1 MiB 超で 400 `invalid_request`、413 は Nginx の 2 MiB 超のみ)。本文の上限は対象外にしたので今回は影響しない。将来テストに加えるときに期待値を決め直す。
- `shellcheck` は未実行(ローカルに未インストール)。必要なら GitHub の ubuntu ランナーなどで実行する。
- it-common のログ名・文言に「pytest」が残る件は、README の出力の表に結合テストとの共通処理の名残であることを書いて決着(許容)。
