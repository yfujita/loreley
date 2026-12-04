# 0010 P7-1 実 Runner での初回の全件実行

作成日: 2026-12-04

## 実施した作業の概要

ユーザーの確認(「commit・push・draft PR まで進める」)を得て、ローカルの変更を commit(`d94ae23`)し、`feature/56-introduce-ci` を push して、main 宛の draft PR #63(https://github.com/yfujita/loreley/pull/63)を作成した。`.github/` を変更しているので、全件が実行された(run 47287816206)。

## 結果: すべてのジョブが成功し、`ci-result` も成功した

- トリガー: `pull_request`(PR の作成で自動実行された。完了条件 1 の確認)
- `changes`: `all=true`(`.github/` の変更により全件)
- ワークフロー全体の壁時計: 8 分 04 秒(07:15:58〜07:24:02 UTC)
- 全ジョブの時間の合計: 33 分 05 秒

### 件数と skip(ローカルの実績との突き合わせ)

| 対象 | CI | ローカル | 判定 |
| --- | --- | --- | --- |
| indexer の単体テスト | 2119 passed(skip なし) | collect 2119 | 一致 |
| api の単体テスト | 3941 passed(skip なし) | collect 3941 | 一致 |
| crawler の単体テスト | 3396 passed(skip なし。`LORELEY_REQUIRE_LINUX_NAMES=1`) | collect 3393(macOS) | CI が 3 件多い(Linux 専用のテストがパラメータ化で増える。減っていない。skip は 0 件で、Linux 専用・権限のテストは skip されていない) |
| web の単体テスト(vitest) | 190 ファイル・3151 tests passed | 190 ファイル・3151 tests passed | 一致 |
| E2E | 729 passed(shard 1: 183、shard 2〜4: 182) | `--list` 729 | 一致 |
| IT(indexer・crawler・api) | 40・17・41 passed | | 失敗・skip なし |
| ruff(python 3 種)、openapi の整合性、build(typecheck 含む) | 成功 | | |

### 各ジョブの所要時間

| ジョブ | 時間 |
| --- | --- |
| it (api) | 7m47s |
| e2e (shard 2 / 3 / 4 / 1) | 4m08s / 4m04s / 4m08s / 3m12s |
| web | 2m32s |
| python (api) | 1m44s |
| it (crawler) | 1m43s |
| it (indexer) | 1m22s |
| python (crawler) | 0m42s |
| python (indexer) | 0m34s |
| openapi | 0m27s |
| e2e-report | 0m25s |
| ci-scripts | 0m07s |
| changes | 0m05s |
| ci-result | 0m05s |

- 壁時計は、最も長い `it (api)`(7m47s)に律速される。E2E は 4 シャードで 3〜4 分(ローカルの直列で約 18 分)。
- E2E のシャード間の偏りは、shard 1 が約 1 分短いだけで小さい。シャード数の変更は不要と判断する(P8 で最終判断)。

## 実 Runner で確認できたこと(0007 の確認事項)

- `ci-scripts` が Runner の既定の Python 3.12 で成功した(ローカルは 3.13.4)。
- 4 シャードが同じ Playwright ブラウザキャッシュキーを使った。ジョブはすべて成功した(キャッシュの保存競合による失敗なし。警告の有無は P7-2 の追加確認で見る)。
- `download-artifact`(pattern + merge-multiple)で 4 つの blob(`Found 4 artifact(s)`)を取得し、結合できた。
- `it` が Runner 上で動いた(`sysctl`、イメージのビルド)。
- `strategy.job-total` が 4 として動いた(各シャードが 182〜183 件で、合計 729 件)。

## 未対応事項

- P7-2: 機能ブランチを base にした検証用 draft PR による、docs のみ・crawler のみ・失敗の注入(flaky のみ / 失敗 / 全成功)の確認。外部に見える操作なので、作成前にユーザーに確認する。
- 「失敗したジョブだけを再実行」したときの `strategy.job-total`・blob の上書き、IT の timeout 時のログの保存(`it-common.sh` が timeout で強制終了されたときの診断出力)は、P7-2 で確認できる範囲で確認する。

## 次にやること

- P7-2 の検証用 PR の作成について、ユーザーに確認する。
