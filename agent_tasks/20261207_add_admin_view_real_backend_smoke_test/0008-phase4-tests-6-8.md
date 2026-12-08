# 0008 フェーズ 4: テスト 6〜8

## 実施した作業の概要

code-implementer がフェーズ 4 を実装し、8 件を連続 3 回実行して安定性を確かめた(2026-12-08)。プロダクトの不具合らしきものは見つからなかった。

## 変更したファイル(すべて新規。`apps/web/tests/real-backend/admin/` 配下)

- `opensearch.spec.ts`(テスト 6)
- `apiErrors.spec.ts`(テスト 7)
- `timezone.spec.ts`(テスト 8)

## 検証

連続 3 回の実行(`scripts/run-admin-real-backend-test.sh`。ローカルはリトライなし):

| 回 | 結果 | スクリプト全体 | Playwright |
| --- | --- | --- | --- |
| 1 | rc=0、8 passed | 121 秒 | 30.0 秒 |
| 2 | rc=0、8 passed | 120 秒 | 28.8 秒 |
| 3 | rc=0、8 passed | 121 秒 | 30.1 秒 |

- flaky なし。デバッグ時の別の 1 回(web イメージのビルドを含む)も 8 件成功(209 秒)。
- モック E2E の `--list` は 729 件のまま。
- 実行後に loreley-it のコンテナ・ボリューム・`data/`・ロック、スクリプト・Playwright・compose のプロセスが残っていない。

メインエージェントの再確認: `apps/web` の lint・format:check・build が成功、モック E2E の `--list` 729 件、loreley-it のコンテナなし、spec に固定の sleep(`waitForTimeout` など)がないこと。

## 判断・設計上の理由

- **テスト 6**: EP-12 を独立に取得し、要約のステータス表示(green(正常) / yellow(注意))を確かめる。インデックスの表はカード幅でページを分けるため、インデックス名の絞り込みに 1 つずつ入力し、列見出しが `['loreley-jobs']`・`['loreley-sources']` だけになることを確かめる。リクエスト送信タブは EP-15 の応答(200、truncated false、`cluster_name` が EP-12 と一致)を読み、画面に「200 成功」・`"cluster_name": "<名前>"`・`GET /_cluster/health` が出て、切り詰めの注記が出ないことを確かめる。
- **テスト 7**(1 件・4 step。各 step で画面と実際の応答の両方を確かめる):
  - (a) 存在しないジョブ: 404 `job_not_found` と J2 の「見つからない」状態
  - (b) 存在しないデータソース: 404 `source_config_not_found` と S2 の「見つからない」状態
  - (c) 重複: Admin API で先に登録し、S3 から同じ ID・違う説明で登録 → 409 `source_already_exists` と識別子の欄の「この識別子は既に登録されています」(0003 I-2 を反映)
  - (d) cron `61 * * * *`: 400 `invalid_request`(`details.errors=[{field:'schedule_cron', reason:'format'}]`)、cron の欄に「5 項目の cron 式で入力してください(例: 0 3 * * *)」と `aria-invalid`、EP-02 は 404 のまま
- **テスト 8**: ブラウザを `America/New_York` にし、期待する `YYYY-MM-DD HH:mm` を `Intl.DateTimeFormat`(`formatToParts`)で独立に組み立てる(製品の `datetime.ts` は使わない)。ページ内の `resolvedOptions().timeZone` で実際に適用されていることを確かめ、Asia/Tokyo の文字列と違うことも確かめる。J2 の受付・開始・終了の値が New York の文字列と完全一致(追加表示がないことを兼ねる)、`datetime` 属性が EP-10 と一致、本文に `Asia/Tokyo`・`JST` を含まない。S1 の説明「実行周期の時刻は Asia/Tokyo(Crawler の設定)で解釈されます。」、S2 の実行周期の補足「Asia/Tokyo(Crawler の設定)で解釈」を確かめる。プランに加えて、S1 の最終クロールの時刻と S2 の見出し「最終クロール <time>」も New York 時刻で確かめる。

## 未対応事項・次にやること

- 所要時間の目安: イメージのビルド後は 1 回約 2 分、初回ビルドを含むと約 3.5 分(フェーズ 6 の文書に書く)。
- 次: フェーズ 6(文書)。ルート README の CI の表(0006 の未対応事項)と `apps/web/README.md` の新しい節、`.claude/rules/e2e-testing.md`。
