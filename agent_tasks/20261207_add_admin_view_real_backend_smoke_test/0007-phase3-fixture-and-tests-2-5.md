# 0007 フェーズ 3: fixture とテスト 2〜5

## 実施した作業の概要

code-implementer がフェーズ 3 を実装・検証した(2026-12-08)。プロダクトの不具合らしきものは見つからなかった。

## 変更したファイル(すべて `apps/web/tests/real-backend/` 配下)

- 新規 `support/ids.ts`: `uniqueSourceId(purpose)` → `rb-<purpose>-<時刻 base36>-<hex 6 桁>`(リトライを含め試行ごとに一意)
- 新規 `support/documentsDir.ts`: データソースごとのディレクトリ(755)とファイル(644 / 000 を明示 chmod)を作り、ホスト側とコンテナ側(`/data/documents/<id>`)のパスを返す
- 新規 `support/seedDocuments.ts`: `crawledSource` とテスト 3 の準備用文書、期待結果(`CRAWLED_SOURCE_EXPECTED`)
- 新規 `support/definitionList.ts`(プランにない): ラベル `<dt>` の完全一致で値 `<dd>` を探す補助。3 つの spec で使う
- 変更 `support/adminApi.ts`: EP-01・02・03・06・10・11(`tab` 必須)・12 の呼び出し、`waitForJobToFinish`、`fileSystemSourceBody`、定数(`JOB_FINISH_TIMEOUT_MS` 60 秒・`READ_LAG_TIMEOUT_MS` 10 秒・`RARELY_FIRING_CRON` `0 3 29 2 *` など)
- 変更 `support/realBackendTest.ts`: worker fixture `realBackend`(実行環境)、worker fixture `crawledSource`(timeout 120 秒。cron `0 3 29 2 *` で登録→クロール→終了待ち→`partially_succeeded` の確認→EP-11 の `tab_counts`(1・1・1・0)と `document_count`(3)の反映待ち→EP-02・EP-01 の最終クロールの反映待ち)
- 新規 spec: `admin/sources.spec.ts`(テスト 2)、`admin/crawl.spec.ts`(テスト 3)、`admin/jobDetail.spec.ts`(テスト 4)、`admin/documents.spec.ts`(テスト 5)

## 検証

| 検証 | 結果 |
| --- | --- |
| `apps/web` の lint / format:check / build | すべて成功 |
| `apps/web` の test | 190 files / 3193 tests 成功 |
| スクリプトで 5 件(dashboard sources crawl jobDetail documents) | rc=0、5 passed(Playwright 24.4 秒、全体 206 秒) |
| スクリプトの `-g` で 1 件に絞って実行 | rc=0、1 passed |
| モック E2E の `--list` | 729 件(変化なし) |

デバッグ中の失敗 2 件は、実装担当の期待値の誤り(スキップの理由の形式、抽出失敗行の `<time>` の数)で、プロダクトの不具合ではない。

## 判断・設計上の理由(プランから変えた期待値)

- **テスト 5 の上限超過行**: EP-11 は `size=null`。画面の期待値は「不明」と「サイズが分かる場合だけ表示」(documents-v0.1 6.3、モック E2E `documentsDisplay.spec.ts:181-182`)。`detected_by=crawler`・`size=null`・`last_job_id` が準備のクロールのジョブであることも確かめる。**0002 の「サイズ 70,000」はこの値に置き換える。**
- **テスト 5 のスキップの理由**: EP-11 の `reason` は「コード: 固定文」の形式(admin-api-v0.6)なので `/^fetch_permission_denied: /` で確かめる。画面では「取得の権限がなかった」「取得段階」「`fetch_permission_denied`」を確かめる。
- **テスト 5 の拒否の確認**: ページが受け取った EP-11 の応答そのもの(`waitForResponse`)を読み、各タブで「想定外の応答」表示(`x1-state-error`)がないことを確かめる。
- **`crawledSource` の cron**: S2 の「実行周期」の補足は cron 設定時だけ出る(`settingsView.ts` の `readSchedule`)ため、cron 付きで登録する。
- **テスト 2**: cron は `0 3 29 2 *`。S2 は開いたときに 1 回だけ読むので、EP-02 の反映を待ってから再読み込みして確かめる。S1 は EP-01 の反映を待ってから開く。
- **テスト 3**: S2 のボタン名は「クロール起動」(プランの「クロールを実行」は誤り)。202 の応答からジョブ ID を取り、スナックバー「クロールを受け付けました(ジョブ ID: …)」→「ジョブを表示」で J2 へ。クロールは約 3 秒で終わるため、J2 を開いた直後は実行待ち・実行中・成功のいずれも許し、自動更新で「成功」になるまで最大 60 秒待つ(`test.setTimeout(150_000)`)。S2 は EP-02 の `last_crawl` が succeeded になるのを待ってから開く。
- **テスト 4**: EP-10 が期待結果と一致し `phase=final` であることを先に確かめ、列挙 5・登録 3(新規 3・更新 0)・スキップ 1・原本サイズ超過 1・エラー(抽出失敗)1、各件数から X1 へのリンク、「文書を確認する」リンク、3 つの `<time datetime>` が EP-10 と一致することを確かめる(表示の形式はテスト 8 で確かめる)。
- 固定の sleep は使わない(上限つきの `expect` / `expect.poll`)。

## 未対応事項・次にやること

- 依存のない Playwright fixture は `{}` を受け取る必要があるため、`eslint-disable-next-line no-empty-pattern` を理由つきで入れた。
- テスト 3 が初期状態として「成功」も許す点と、テスト 5・8 の期待値の独立性は、test-reviewer に重点的に見てもらう。
- 次: フェーズ 4(0008)。
