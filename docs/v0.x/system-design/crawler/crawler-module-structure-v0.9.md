# Crawler モジュール構成設計書 v0.9(v0.8 への追補: 上限で打ち切った列挙の完了)

- 版: v0.9
- 更新日: 2026-12-19(v0.8 は 2026-12-18)
- 前版: `crawler-module-structure-v0.8.md`(変更しない。v0.8 の前版は `crawler-module-structure-v0.7.md`)
- 本書の形: **追補**(`connector/connector-web-v0.5.md` と同じ形)。モジュール構成は **v0.8 と本書を組で読む**。本書にない節は v0.8 のまま。見出しの番号は v0.8 の節番号を指す。
- 位置づけ(v0.8 のまま): 本書は仕様を変えず、再掲もしない。仕様の正本は `connector/connector-interface-v0.5.md`(以下 interface v0.5)の 3.3 の 2a・9、`crawler-architecture-v0.8.md`(以下 architecture v0.8)の 3.3.1・4.5、`connector/connector-web-v0.6.md`(以下 Web v0.6)の 6.8。
- 出典: タスク `20261219_complete_web_crawl_at_page_limit`(GitHub Issue #126)。
- v0.9 の改訂の要点: 打ち切りの項目 `truncated_at_page_limit` の置き場(`connectors/interface/`)、形の検査(`documents` の列挙の包み)、警告 `page_limit_reached` の記録(`crawl`)、Web の列挙の内部(`connectors/web/`)を、v0.8 の既存の置き場にそのまま足す。**モジュールの分割・依存ルール・公開する入口は変えない**。新しい `CM-*` の ID は足さない(置き場は v0.8 の `secret_url_excluded_count`・`secret_urls_excluded` と同じで、既存の規則から導出できるため)。
- 変更した節: 4.5、4.7、4.10。

---

## 4.5 `crawl` への追記

- **上限で打ち切った列挙の警告**(v0.9。確定。記録することは architecture CA-K-26、名称・位置・順は CA-P-81): 列挙の読み取り(`crawl/run.py` の `_read_chunk`)が `Completed` を受けたとき、`truncated_at_page_limit` が `None` でなければ、`WarningLog` に `page_limit_reached`(`max_pages`)を足す。`secret_urls_excluded` より先に足す。警告コードの定数は `crawl/warning_log.py` に置く(既存の警告コードと同じ)。打ち切った `Completed` の後の処理(手順 11 以降)は変えない。

## 4.7 `documents` への追記

- `Completed` の打ち切りの項目(v0.9。interface v0.5 3.3 の 9。形の検査は CI-P-22。確定): 列挙の包みの形の検査(`documents/enumeration.py` の `_check_shape`)で、`truncated_at_page_limit` が `None` か 1 以上の `int`(`bool` を除く)であることを確かめ、違反は `connector_internal_error`(source)にする。値はそのまま `Completed` で `crawl` に渡す。

## 4.10 `connectors` への追記

- `interface/` の追加(v0.9。interface v0.5 3.2。確定。CI-K-16・CI-P-22): `Completed` の項目 `truncated_at_page_limit: int | None`(既定 `None`)。FS は変えない(既定の `None` のまま)。
- `web/` の内部(v0.9。Web v0.6 6.1・6.8。確定 CW-P-79・82・83): `enumeration.py` の上限の判定(取り出した URL が処理済みでなく、要求した数が `max_pages` に達していたら `Completed` を返す。robots の判定の前)と、見つけた URL の数の上限(`_DISCOVERED_URLS_PER_PAGE`)の削除。`classify.py` の `page_limit_error`・`discovered_limit_error` の削除。`robots.py` は変えない。`web/` の外への依存は増えない(`connectors.interface` と `common` だけ。v0.5 の Web の 12.1 のまま)。
