# ui-admin フロントエンドアーキテクチャ設計書 v0.10(v0.8・v0.9 への追補)

- 版: v0.10(列挙中に飛ばした対象の警告 `enumeration_errors_skipped` を、J2 の既知の警告に加える)
- 更新日: 2026-12-27(v0.9 は 2026-12-19)
- 前版: `ui-admin-frontend-architecture-v0.9.md`(変更しない。v0.8 への追補)
- 本書の形: **追補**。v0.8・v0.9・本書を組で読む。食い違うところは新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.8 の節番号を指す。
- 出典: タスク `20261227_crawler_skip_errors`(GitHub Issue #158)の要件定義 `agent_tasks/20261227_crawler_skip_errors/0000-requirements-definition.md` と、作業プラン `0001-work-plan.md` の D7・D8。`system-design/crawler/crawler-architecture-v0.9.md` の 3.3.1・4.2、`system-design/api/admin/admin-api-v0.8.md` の 5.2、機能設計 `ui-admin-functions-v0.7.md` の 3.3。
- 区分: 件数・分類を Admin View で分かるようにすることは**確定**(CA-K-27)。警告のコード名・項目(CA-P-83)は、プランで採用した案(ユーザーの包括指示による。個別の確認はない)。見出し・詳細文・分類の日本語表記は、UI デザイン仕様 `ui-design/admin/jobs` の最新版が正本。
- **変更した節**: 5.7(J2 の警告)、12.6(FARC-U-12 の (2))。**API・ルーティング・状態管理・モジュールの置き場は変えない**(`features/jobs/catalogs/warningCatalog.ts` の `KNOWN_WARNINGS` に 1 行足す。`ui-admin-frontend-module-structure-v0.11.md` は変えない)。新しい FARC の ID は足さない。

---

## 5.7 への追記(J2 の警告 `enumeration_errors_skipped`)

ジョブ記録の `warnings[]` に、`{code: "enumeration_errors_skipped", count, reasons: [{reason, count}], examples: [{reason, target}]}` が載る。画面は既知の警告として、件数・分類ごとの件数・例を出す。

`warnings[]` の要素は型が付かない(OpenAPI では任意の項目を持つオブジェクト)ので、項目ごとに形を確かめる。形が違っても画面を壊さない。

| 項目 | 使える条件 | 満たさないとき |
| --- | --- | --- |
| `count` | 正の整数 | 見出しに件数を書かない(`secret_urls_excluded` と同じ作り) |
| `reasons[]` | 配列で、要素の `reason` が文字列、`count` が正の整数 | 満たさない要素を飛ばす。1 つも残らなければ内訳を書かない |
| `examples[]` | 配列で、要素の `target` が文字列 | 満たさない要素を飛ばす。1 つも残らなければ例を書かない |

- `reason` の値(interface v0.7 の 8 値)は日本語に直して出す。知らない値は、コードをそのまま出す。
- 出す例の数は、既存の `invalid_external_id` と同じ `MAX_EXAMPLES`(3 件)にそろえる(採用した案。UI デザイン仕様が別の数を決めたら、それに従う)。
- `target` は取得元が決める文字列なので、テキストとして表示する。HTML として解釈せず、リンクにもしない。
- 既存の `examplesOf` は `external_id` を読む。この警告の例は `target` なので、別に読む。

**状態の変化の影響**: スキップだけのジョブが `partially_succeeded` から `succeeded` に変わる。画面のコードは `status` の値をそのまま表示しているので変えない。次のテストデータ・期待値は、`succeeded`(「成功」)に改める: `apps/web/tests/real-backend/support/seedDocuments.ts`、`apps/web/tests/real-backend/admin/jobDetail.spec.ts`。あわせて、`apps/web/README.md` の実バックエンドのテストの一覧(`jobDetail.spec.ts` の行)の「状態『一部成功』」を「状態『成功』」に直す。

**テスト**:

- Vitest(`warningCatalog`): 既知の警告になること。`count` がない・0・整数でない。`reasons`・`examples` がない・配列でない・要素の形が違う。知らない `reason`。例が 3 件を超える。
- E2E(`tests/e2e/admin/jobs/jobDetail.spec.ts`): 警告のある「成功」のジョブの J2 に、件数・分類・例が出ること。警告のないジョブに出ないこと。

**版の組み合わせ**: 古い Admin View は、この警告を「未知の警告」と表示する(表示だけの問題)。同じ PR で両方を変える。

## 12.6 への追記(FARC-U-12 の (2))

- v0.10 で警告 `enumeration_errors_skipped`(`count`・`reasons`・`examples`。CA-P-83)を既知に加えた。コード名・項目・分類の値が変わったら、5.7 と `warningCatalog` を直す。
