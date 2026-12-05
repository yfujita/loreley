# 0011 P7-2 検証用 PR による選択実行と失敗時の確認

作成日: 2026-12-04

## 実施した作業の概要

ユーザーの確認(「3 本を作ってよい」)を得て、`feature/56-introduce-ci` を base にした検証用の draft PR を 3 本作り、CI の選択実行と失敗時の振る舞いを確かめた。確認後、3 本ともクローズし、リモート・ローカルのブランチと作業ツリーを削除した(マージはしていない)。

## 結果

| 検証 | PR・run | 結果 |
| --- | --- | --- |
| (a) docs のみ | #64 / 47294959646 | `changes`・`ci-result` だけ成功。ほかの 7 ジョブは skipped。 |
| (b) crawler のみ | #65 / 47294969774 | `python (crawler)`・`it (crawler)`・`it (api)` だけ実行(成功)。indexer・web・openapi・e2e・ci-scripts・indexer IT は skipped。`ci-result` 成功。 |
| (c-1) flaky のみ | #66 / 47295300237 | `ci-result` 成功。`flaky_count=1` が `ci-result` まで伝わった。`playwright-report` が保存され、HTML と Trace(`test.trace`)を含む。 |
| (c-2) 失敗(単体・E2E・crawler IT を各 1 件) | #66 / 47296590802 | `ci-result` 失敗。理由は「python / e2e / it ジョブが failure」と名指し。`fail-fast: false` により E2E shard 1〜3 と `it (api)` は最後まで成功。成果物 `playwright-report`(失敗した E2E の記録)と `it-crawler-logs`(失敗したテストのログと `docker compose ps -a`)を取得できた。 |
| (c-3) 注入を戻す | #66 / 47297944259 | 差分が空になり、`changes` が何も実行しない判定にして `ci-result` だけ成功(空の差分は何も実行しない仕様の確認)。E2E は動いていないため、「全成功で `playwright-report` が保存されない」は、初回の全件実行(#63 の run 47287816206、E2E あり・全成功)の成果物が blob 4 つだけであることで確認した。 |

## 判断

- c-3 は意図(全ジョブが動いて全成功)どおりの実行にならなかったが、同じ性質を初回の全件実行で確認できたため、追加の実行(手動実行など)はしなかった。
- 検証用 PR のクローズと、ブランチの削除は、「確認後にクローズしてブランチを削除する」と説明して承認を得た範囲で行った。`gh pr close --delete-branch` ではリモートのブランチが消えなかったため、`git push origin --delete` で削除した。

## 実 Runner での確認が取れた点(0007 の確認事項)

- 取れた: Python 3.12 の `ci-scripts`、4 シャードの Playwright キャッシュ(失敗なし)、blob の結合、`strategy.job-total`、IT の失敗時の診断出力と成果物、失敗時の `fail-fast: false`
- 未確認(Ruleset 設定後・実運用で確認): 失敗したジョブだけの再実行時の blob の上書き、IT の timeout 時のログ保存、download-artifact で一致する成果物が 0 件のとき、必須チェックが Pending のままになる経路、通知の宛先、Bypass の名称、候補検索、skip キーワード

## 未対応事項

- P8: README の所要時間の 4 行を実測値で埋める(`0010` の値)。document-reviewer の再レビュー
- 上記の「未確認」

## 次にやること

- P8 に進む。
