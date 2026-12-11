# 0012 フェーズ 9: PR と CI

- 日付: 2026-12-12
- 担当: メインエージェント
- プラン: `0002-work-plan.md` のフェーズ 9

## 実施した作業

- ブランチ `feature/search-view-foundation` を push し、PR #114(https://github.com/yfujita/loreley/pull/114)を作成した(マージはユーザー)。
- PR の CI の `ci-result` が**成功**した(`changes`・`web`・`openapi`・`e2e`(4 シャード)・`e2e-report`・`it (api)`・`python (api)`・`admin-real-backend` が成功、`ci-scripts` はスキップ)。`admin-real-backend`(Docker のビルドを含む)も成功したので、Dockerfile の `COPY` の追加は効いている。

## CI の実測(HO-101 の (3)(5)、SFE-U-5・SFE-U-9)

run 48846705614(PR #114)と、基準の run 48603191460(`main`。0003)の比較。

| ジョブ | 基準 | PR #114 | `timeout-minutes` に対する最長の割合 |
| --- | --- | --- | --- |
| e2e (shard 1) | 4 分 23 秒 | 4 分 21 秒 | — |
| e2e (shard 2) | 5 分 37 秒 | 8 分 10 秒 | — |
| e2e (shard 3) | 9 分 20 秒 | 4 分 2 秒 | — |
| e2e (shard 4) | 4 分 53 秒 | 3 分 59 秒 | 最長 8 分 10 秒 / 30 分 = 27% |
| web | 2 分 34 秒 | 2 分 34 秒 | 2 分 34 秒 / 20 分 = 13% |

- テストが 731 件に増えてシャードの割り当てが変わったので、シャードごとの比較はできない。最長は 9 分 20 秒 → 8 分 10 秒で延びていない。2 つの開発サーバーを起動する影響は見えない。
- 目安(最長のシャードが 30 分の 7 割を超える)に遠く、**`ci.yml` の `timeout-minutes` の変更は要らない**(ユーザーへの確認も不要)。
- `web` ジョブは `npm run build` が 2 回の `vite build` になったが、所要時間は基準と同じ(2 分 34 秒)。ローカルでは +7.0 秒(0007)。

## 更新

- `docs/v0.x/system-design/api/api-base-design-v0.9.md`: HO-96 の状態欄に PR #114 の CI が成功したこと、HO-101 の (3)(5) に CI の実測を追記し、「未確認」を外して残りを (4)(6) だけにした。冒頭の改訂履歴の記述も合わせた。

## 次にやること

- 追加のコミットを push し、`ci-result` の再成功を確認する
- フェーズ 10: `task-reviewer` によるタスク全体のレビュー
