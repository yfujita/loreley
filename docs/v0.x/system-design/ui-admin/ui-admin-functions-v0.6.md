# Admin View 機能設計書 v0.6(v0.5 への追補)

- 版: v0.6(v0.5 に、**Web Connector の `max_pages` に達したクロールの扱いの変更への追従**として、AF-8(3.3)の警告の記述を 1 点足した追補)
- 更新日: 2026-12-19(v0.5 は 2026-12-18)
- 前版: [ui-admin-functions-v0.5.md](./ui-admin-functions-v0.5.md)(変更していない)
- 本書の形: **追補**。v0.5 と本書を組で読む。本書にない節・ID・機能・区分は v0.5 のまま。見出しの番号は v0.5 の節番号を指す。
- 改訂履歴(v0.6。2026-12-19): タスク `20261219_complete_web_crawl_at_page_limit`(GitHub Issue #126)。出典: 要件定義 `agent_tasks/20261219_complete_web_crawl_at_page_limit/0000-requirements-definition.md`(以下「0000」)、Web Connector 設計書 `system-design/crawler/connector/connector-web-v0.6.md`(以下 Web v0.6。v0.4・v0.5 と組で読む)の 6.8、`system-design/crawler/crawler-architecture-v0.8.md`(以下 CA v0.8)の 3.3.1。**新しい機能 ID・区分(MVP/将来拡張)は足していない**。既存の AF-8 で扱う警告に 1 種類を加えた。
  - **変更した節**: 3.3(AF-8 の警告の箇条)。
  - 区分: 上限に達したことをジョブの結果に記録し Admin View で分かるようにすることは確定(0000。Web v0.6 の CW-K-40、CA v0.8 の CA-K-26)。警告のコード名・項目も確定(CA-P-81。U2 で承認。2026-12-19)。
  - 画面の見た目・文言(警告の見出し・詳細、データソースのフォームの `max_pages` の説明文)は UI デザイン仕様(web-ui-designer。本タスクの D2)が決める。本書は機能の範囲だけを書く。

---

## 3.3 への追記(AF-8 の警告)

v0.5 の 3.3 の「Web のクロールの警告」の箇条の後に、次を加える。

- **Web のクロールの上限到達の警告**(v0.6): Web のクロールが設定 `max_pages` に達して列挙を打ち切ったとき、ジョブは失敗にならず(スキップなどがなければ「成功」)、上限に達したことがジョブ記録の警告に記録される(確定。CW-K-40・CA-K-26。0000)。Admin View は、これを既知の警告として、上限の値つきで示す(コード名 `page_limit_reached`・項目 `max_pages`。確定。CA-P-81)。上限に達しなかったジョブには出ない。警告はジョブの状態・削除を変えない。上限の外の文書は登録されず、以前に登録した文書は TTL の後に削除されうる(確定。CW-K-39)ので、詳細文で管理者に対処(範囲の見直し・`max_pages` の引き上げ)を示す。見出しと詳細文は UI デザイン仕様 `ui-design/admin/jobs` の最新版(本タスクの D2 で改訂)のとおり。
- データソースの登録・編集(AF-1)の `max_pages` の説明は、「上限に達したら打ち切って完了し、警告を残す。上限の外の文書は TTL の後に削除されうる」という動き(Web v0.6 3.1)に合わせる(文言は UI デザイン仕様 `ui-design/admin/sources` の最新版)。
