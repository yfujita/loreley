# ui-admin フロントエンドアーキテクチャ設計書 v0.11(v0.8〜v0.10 への追補)

- 版: v0.11(クロールの途中再開の指定と、結果の表示)
- 更新日: 2026-12-31(v0.10 は 2026-12-27)
- 前版: `ui-admin-frontend-architecture-v0.10.md`(変更しない)
- 本書の形: **追補**。v0.8〜v0.10・本書を組で読む。食い違うところは新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.8 の節番号を指す。
- 出典: タスク `20261231_crawl_state_persistence`(GitHub Issue #179)の要件定義 0000 の要件 3 と、作業プラン 0001 の D24。`system-design/api/admin/admin-api-v0.9.md` の 4.1・5.2、機能設計 `ui-admin-functions-v0.8.md`。
- 区分: 本書の内容は**採用した案**(FARC-P-55。ユーザーの包括指示による。個別の確認はない)。文言は、UI デザイン仕様 `ui-design/admin/sources`・`jobs` の最新版が正本。
- **変更した節**: 5.7、7.5。ルーティング・状態管理・モジュールの置き場は変えない。

---

## 7.5 への追記(DLG-1・DLG-4 の本文)

- EP-06 の本文は、`force_delete`・`rewrite_mode`・`resume_if_available` の 3 項目を常に明示して送る(これまでは 2 項目)。
- DLG-1: `CrawlStartOptions`(`dialogs/crawl-start/crawlOptions.ts`)に `resumeIfAvailable`(初期値 `false`)を足す。危険度の水準・確認チェック・実行ボタンの文言を決める関数には影響させない。
- DLG-4: `resume_if_available` は常に `false`。元のジョブの値を使わない。
- 409 `lock_held` のときの「反映されていない指定」に、再開の指定を足す(`refusal.ts` が使う `optionNames`)。

## 5.7 への追記(J2 の「再開」の行)

`features/jobs/components/JobSummaryCard.vue` に 1 行足す。表示を決める処理は、入力がジョブ詳細だけの純粋な関数にして `features/jobs` に置く。

| `job_type` | `resume_if_available` | `resume` | 表示(文言は jobs v0.6 の 2.4) |
| --- | --- | --- | --- |
| `source_delete` | — | — | 行を出さない |
| `crawl` | null | null | 行を出さない(古いジョブ) |
| `crawl` | false | どちらでも | 指定なし |
| `crawl` | true | null(終わっていない) | 実行の開始時に決まる |
| `crawl` | true | null(終わった) | 判定の前に終わった |
| `crawl` | true | `mode=resumed` | 途中から再開 |
| `crawl` | true | `mode=new` | 最初から開始と、理由 |

- 知らない `mode`・`new_run_reason` は、コードをそのまま出す。件数が null の項目は出さない。
- `resumed_from_job_id` は、J2 へのリンクにする。
- `RegistrationCard.vue` は、`mode=resumed` のときだけ、中断の前の分を含むことを示す文を足す。

**テスト**: Vitest は、上の表の全行と、知らない値・null の件数。E2E は、DLG-1 で指定して送られる本文、既定のオフ、J2 の再開・最初から開始の表示。

## 12.3 への追記

| ID | 内容 | 代わりの案 |
| --- | --- | --- |
| FARC-P-55 | 本文は 3 項目を常に明示する。表示の決定は純粋な関数にまとめる | 指定したときだけ送る。DLG-4 で送り忘れと区別できない |
