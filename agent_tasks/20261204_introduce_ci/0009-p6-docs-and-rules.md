# 0009 P6 文書とエージェント向けルールの更新

作成日: 2026-12-04

## 実施した作業の概要

document-writer が、README の CI の章とエージェント向けルールを更新した。document-reviewer の 1 回目のレビュー(Critical 0・Important 5・Suggestion 6・Nitpick 1)に対応し、修正後の再レビューで Critical 0・Important 0 を確認した(下の「再レビューの結果」)。

## 変更したファイル

- `README.md`: 「## CI」章を末尾に追加(約 186 行)。トリガー、依存関係の表(正本は `ci_changes.py`)、ジョブ、品質ゲート、E2E の不安定さへの対処、失敗時の調査、シャード数を変えるとき、所要時間、Ruleset の設定、`ci-result` が報告されないとき、定期実行(失敗時・無効化時)、緊急時の無効化とロールバック、運用上の注意
- `apps/web/README.md`: 「Issue #56。導入予定」「CI の導入前は」を導入後の内容に更新。`playwright.config.ts` の CI 分岐を追記。「全件」の行の右列を「ローカル: `admin/` 全体 + `infrastructure/`(全件は PR の CI で確かめる)」に変更
- `.claude/rules/e2e-testing.md`: 方針と表の抜粋の「全件」の行を、全件は CI が担い、ローカルは `admin/` 全体 + `infrastructure/` に変更
- `.claude/rules/task-workflow.md`: 「PR と CI」節を新設。完了チェックリストに「PR を作る作業のときは、PR の CI(`ci-result`)が成功していることを確認している」を追加
- `CLAUDE.md`: 参照先に CI を 1 行、開発ルールに「`main` への直接 push 禁止・PR 必須・`ci-result` が必須チェック・ローカル検証は省かない」を 1 行追加

## document-reviewer 1 回目の指摘と対応

| 指摘 | 対応 |
| --- | --- |
| I1 ロールバックの手順が不完全(revert PR は ci.yml を削除するので `ci-result` が報告されず、必須チェックが Pending のまま残る) | 順序つきの手順に書き直し(必須チェックを一時的に外す → revert PR をマージ → Ruleset から `ci-result` を削除)。ワークフローの挙動からの推論で、実 Runner での確認が要ると明記 |
| I2 E2E の「全件」の行と「ローカルでは全件を実行しない」の矛盾 | ローカルは `admin/` 全体 + `infrastructure/`、全件は PR の CI、に 3 か所で揃えた |
| I3 定期実行の失敗通知の宛先 | cron の行を最後に変更したユーザーに届く。週 1 回の `gh run list` 確認、main にマージされてから動く、外部通知は未導入 |
| I4 「skipped は必須にできない」は公式と食い違う | skipped は必須チェックで合格扱いになり「必要なのにスキップ」を検出できない、matrix の名前が動的、が正しい理由と直した |
| I5 CODEOWNERS 運用が単独運用では成立しない | 作成者は自分の PR を承認できない。所有者が複数のときだけ有効と注記。CODEOWNERS ファイルは追加していない |
| S1〜S5、N1、軽微 | `gh run download -D` の例、flaky の説明、所要時間の導入文(未計測)と出典、Ruleset 手順の追記、skip キーワードとトレーラー、優先 5 の例、`playwright-report` の保存条件 |
| S6 task-workflow.md の「push・PR の作成・マージは、ユーザーの確認を取る」は要件にない方針 | **ユーザーに確認し、「マージだけをルールにする」と決まった。** `task-workflow.md:103` を「PR のマージはユーザーが行う(エージェントはマージしない)」だけにした |

## 検証

- `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s .github/scripts`: 156 件成功(メインエージェントも再実行)
- `cd apps/web && npx prettier --check README.md`: 通過(メインエージェントも再実行)
- 数値・表は、document-reviewer が `ci.yml`・`ci_changes.py`・`ci_result.py`・`ci_e2e_report.py` と全行突き合わせて一致を確認(1 回目)

## 判断・設計上の理由

- CODEOWNERS ファイルは追加しない(要件にない。単独運用では作成者が自分の PR を承認できないため、設定すると `.github/` を変更する PR がマージできなくなるおそれがある)。README に「所有者が複数のときだけ有効な任意の運用」と書くだけにした。
- `docs/` 配下の設計書は、今回の範囲外のため更新しない。

## 未対応事項

- `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md:18` に「CI での全件実行の方針は #56 で検討する」が残っている(範囲外。新版を作るかはユーザー判断)
- README の依存関係の表と `ci_changes.py` の同期は人手のまま(自動検査はない)
- README の「全件実行の所要時間」4 行は `(P8 で実測値を記入)`。P8 で埋め、document-reviewer に再レビューを依頼する
- GitHub 側の挙動に基づく記述(I1 の Pending、I3 の通知宛先、S4 の候補検索、S5 のキーワード)は、実 Runner・Ruleset 設定後に確認する(P7・P10)


## 再レビューの結果(document-reviewer 2 回目)

Critical 0・Important 0。1 回目の指摘(I1〜I5、S1〜S6、N1)はすべて解消。依存関係の表(`RULES` と全行)、ジョブ表、品質ゲート、cron、concurrency、`playwright-report` の保存条件は正本と一致。GitHub の公式の挙動(通知の宛先・デフォルトブランチ・60 日・スキップのキーワード・skipped のチェックが Pending になること)も公式ドキュメントと一致した。公式に明文がない 2 点(必須チェックの候補検索、唯一のコードオーナーの自己承認)は、README が「ことがある」「回避できる」と控えめに書いていて妥当。prettier・内部リンクも問題なし。

残った Suggestion 4・Nitpick 4 のうち、N-d(「運用上の注意」の重複。軽微)以外を document-writer が修正した。

| 指摘 | 対応 |
| --- | --- |
| S-a Bypass list の記述が項目 3 と 4 で食い違う | For pull requests only のモードで揃えた(README.md:210・212) |
| S-b 緊急時・ロールバックの置き場所、再有効化後の PR の扱い | `### 緊急時の無効化とロールバック` を独立した節にし、無効化中の PR は空コミットの push か close/reopen で CI を再実行する手順を追加(推論であり、実 Runner で確認する) |
| S-c 恒久文書から `agent_tasks/<タスク名>/` を参照 | 「アーカイブ後は `agent_tasks/_archive/` 以下」と添えた |
| S-d api IT「約 9 分」の根拠 | 23 件の時点で 7.8〜9.0 分、41 件では pytest のみ 467 秒の記録、と区別して書いた |
| N-a blob の保存条件の表現 | 「(キャンセルを除き、成否にかかわらず)」に揃えた |
| N-b e2e-testing.md の「Web を変更した PR」 | 「`.md` だけの変更を除く」を追記 |
| N-c「main への直接 push は禁止」が Ruleset の設定前は有効でない | `task-workflow.md`・`CLAUDE.md` に「Ruleset をユーザーが設定して有効にする。設定前は有効でない」を追記 |
| N-d 運用上の注意の重複 | 対応しない(重複は軽微) |

修正後の再々レビューは省略する。理由: 文書の小修正だけで、メインエージェントが 156 件のテスト・prettier・actionlint の成功と、旧節名への参照が残っていないことを確認した。最終のタスクレビューで確認する。

## P6 の総括

P6 を完了とする。`docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md:18` の古い記述は範囲外(ユーザー判断)。

## 未対応事項(最終)

- README の依存関係の表と `ci_changes.py` の同期は人手のまま
- README の「全件実行の所要時間」4 行は `(P8 で実測値を記入)`
- 実 Runner・Ruleset 設定後に確認する GitHub 側の挙動: Pending のまま残ること(I1)、通知の宛先(I3)、候補検索(S4)、Bypass のモード名、スキップのキーワード(S5)、無効化中の PR の CI 再実行(S-b)

## 次にやること

- P7(実 Runner での検証)。ブランチの commit・push、PR の作成、検証用 PR の作成とクローズは、そのつどユーザーに確認する。
