# 0014 PR と CI

## 実施した作業の概要

2 コミット(実装・作業記録)で push し、PR #105 を作成した(2026-12-08)。PR の CI(run 47968888451)はすべて成功した。CI の実測をルート README に追記した。

- PR: https://github.com/yfujita/loreley/pull/105(マージはユーザーが行う)
- コミット: `127e8c0`(実装)、`96e064c`(作業記録)

## CI の結果(run 47968888451。`.github/**` の変更のため全件実行)

- `ci-result`: success。全ジョブ success(changes・web・openapi・ci-scripts・python ×3・it ×3・e2e ×4・e2e-report・admin-real-backend)
- `admin-real-backend`: success。ジョブ全体 2 分 45 秒、Playwright 23.3 秒、**8 passed、リトライなし(flaky 0 件)**
- **Linux でのスキップ**: `documents.spec.ts`(スキップのタブ 1 件の行)と `jobDetail.spec.ts`(状態「一部成功」・スキップ 1)が成功し、`crawledSource` の準備(EP-11 の `tab_counts` の skipped=1 を待つ)も通ったので、Linux の bind mount でも権限 000 のファイルでスキップを作れたことを確認した。ゲート G1 は最後まで不要。
- **成果物の階層**: `admin-real-backend-logs` を展開すると、直下に `admin-real-backend.log`・`apps/web/playwright-report/real-backend/`・`tests/integration/admin-real-backend/results/`。README の記載(0012 で修正)と一致。`apps/web/test-results/real-backend/` は失敗がなかったため trace がなく、含まれない(`trace: 'retain-on-failure'` どおり)。
- 壁時計 8 分 32 秒(api の IT 8 分 15 秒で決まる。新ジョブは並列で全体を延ばしていない)。

## 変更したファイル

- `README.md`: 「CI での実測値」に PR #105 の実測を追記

## 未対応事項・次にやること

- README の追記をコミット・push し、CI(`ci-result`)の成功を確かめる。
- task-reviewer でタスクレビュー。
