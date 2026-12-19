# ui-admin フロントエンドアーキテクチャ設計書 v0.9(v0.8 への追補)

- 版: v0.9(v0.8 に、**Web Connector の `max_pages` に達したクロールの警告 `page_limit_reached`** を J2 の既知の警告に加える追補)
- 更新日: 2026-12-19
- 前版: `ui-admin-frontend-architecture-v0.8.md`(変更しない)
- 本書の形: **追補**。v0.8 と本書を組で読む。本書にない節は v0.8 のまま。見出しの番号は v0.8 の節番号を指す。
- 出典: タスク `20261219_complete_web_crawl_at_page_limit`(GitHub Issue #126)の要件定義 `agent_tasks/20261219_complete_web_crawl_at_page_limit/0000-requirements-definition.md`、Web Connector 設計書 `system-design/crawler/connector/connector-web-v0.6.md`(以下 Web v0.6)の 6.8.4・13.6、`system-design/crawler/crawler-architecture-v0.8.md` の 3.3.1、機能設計 `ui-admin-functions-v0.6.md` の 3.3。
- **区分**: 上限に達したことをジョブの結果に記録し Admin View で分かるようにすることは**確定**(CW-K-40・CA-K-26)。警告のコード名 `page_limit_reached`・項目 `max_pages` も**確定**(CA-P-81。U2 で承認。2026-12-19)。見出し・詳細文は UI デザイン仕様が正本(本タスクの D2)。
- **変更した節**: 5.7(J2 の警告)、12.6(FARC-U-12 の (2))。**API・ルーティング・状態管理・モジュールの置き場は変えない**(`features/jobs/catalogs/warningCatalog.ts` の `KNOWN_WARNINGS` に 1 行足すだけ。`ui-admin-frontend-module-structure-v0.11.md` は変えない)。新しい FARC の ID は足さない。
- **S4 の影響の注意(同じ版での追記)**: 注意(`source-form-web-change-warning`)を、`max_pages` を保存値より下げたときにも出す。判定は `connectors/web.ts` の `isMaxPagesLowered` を足し、`CONNECTORS.web.affectsRegisteredDocuments` で `hasScopeChanged` と合わせる。見出し・本文は `ui-design/admin/sources-v0.6.md` の 2.5。`ui-admin-frontend-module-structure-v0.11.md` の 3.9 にある見出しと判定の記述は、本追記を優先する。

---

## 5.7 への追記(J2 の警告 `page_limit_reached`)

- **J2 の警告 `page_limit_reached`(v0.9。Web v0.6 6.8.4・13.6)**: Web のクロールが `max_pages` に達して列挙を打ち切ったとき、ジョブ記録の `warnings[]` に `{code: "page_limit_reached", max_pages: <上限の値>}` が載る(確定。記録することは CW-K-40、コード名・項目は CA-P-81)。B は要素をそのまま返す(B 5.2。Admin API は変えない)。画面は**既知の警告**として、見出しと詳細文を出す(文言の正本は UI デザイン仕様 `ui-design/admin/jobs` の最新版。本タスクの D2)。F 3.5 の `warningCatalog` の `KNOWN_WARNINGS` に 1 行足す。上限の値は `max_pages` が正の整数のときだけ見出しに出す(`secret_urls_excluded` の `count` と同じ作り)。値がない・正の整数でないときは、値なしの見出しにする(画面は壊さない)。未知のコードの扱い(一般的な文言)は変えない。
- テスト(Vitest。`features/jobs/catalogs` の純関数): `page_limit_reached` が既知の警告になること(`max_pages` がある・ない・整数でない・0・巨大な値(3 桁区切り))。E2E(`tests/e2e/admin/jobs/`): 警告のあるジョブの J2 に表示され、警告のないジョブに表示されないこと。データソースのフォームの `max_pages` の説明文(`features/sources/form/connectors/web.ts`)は UI デザイン仕様 `ui-design/admin/sources` の最新版の文言に合わせ、Vitest と `tests/e2e/admin/sources/` で確かめる。
- **版の組み合わせ**: 古い Admin View はこの警告を「未知の警告」と表示する(表示だけの問題。Web v0.6 15.1)。**Crawler の変更を出す前に `KNOWN_WARNINGS` に足す**(v0.8 の `secret_urls_excluded` と同じ注意)。

## 12.6 への追記(FARC-U-12 の (2))

- v0.9 で警告 `page_limit_reached`(`max_pages`。CA-P-81。確定)を既知に加えた。コード名・項目が変わったら 5.7 と F の `warningCatalog` を直す。
