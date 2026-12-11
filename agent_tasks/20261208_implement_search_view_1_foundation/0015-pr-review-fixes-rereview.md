# 0015 PR #114 レビュー対応(0014)の再レビューと CI

- 日付: 2026-12-12
- 対象: コミット `ed20cb1`(0014 の対応)

## test-reviewer の再レビュー

- 判定: **指摘なし**(Critical・Important なし。Suggestion 2・Nitpick 1 は任意)
- I-1・I-2 は指摘どおり解消。拒否・許可のサンプルは十分で、誤検出・見逃しは今回の範囲では見つからなかった(`dependencyRules.test.ts` 461 件成功)。
- 削除した 1 件(`WRITE_TIMEOUT_MS` が 90 秒)は、`src/admin/api/client.test.ts` の「定数は 45 秒・90 秒」と、POST が 90 秒で時間切れになる境界のテストが残っており、検査の抜けにならない。
- 変異確認 4 件(先読みの除去・`{1,2}` を `{2}` に・動的 import のセレクターの無効化・shared のテンプレート規則の無効化)で、いずれもテストが失敗した。作業ツリーは復元済み。

## 任意の指摘(対応しない。申し送り)

- 型位置の `import('../api/generated/…').X` は R2・SR-2 で止まらない(`TSImportType` を持たない)。`@/admin/api/generated/…` の型位置 `import()` も同様の既存の限界で、今回の回帰ではない。将来 `buildTestRules` に `TSImportType[source.value=…]` を足す。
- `../api/index.js` のように拡張子が `.ts` 以外の公開口は拒否される(このリポジトリに慣習はなく実害は小さい)。
- `src/admin|search` のテストが `../../shared/api/…` を相対 import すると誤検出される(`@/shared/api/…` を使う。0014 に記載済み)。

## CI

- PR #114 の `ed20cb1`(run 48893023563): `ci-result` 成功。`web` 2:11、e2e 4 シャードは 3:26 / 4:09 / 4:35 / 4:55、`it (api)`・`admin-real-backend`・`openapi`・`python (api)`・`e2e-report` 成功、`ci-scripts` は対象外でスキップ。
