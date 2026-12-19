# Crawler 決定事項(実装着手のための要約)v0.7(v0.6 への追補)

- 版: v0.7
- 更新日: 2026-12-19(v0.6 は 2026-12-18)
- 前版: `crawler-design-decisions-v0.6.md`(変更していない)
- 本書の形: **追補**。v0.6 と本書を組で読む。本書にない節・行は v0.6 のまま。**この文書は何も決めず、各新版の区分を写しただけ**(v0.6 と同じ)。
- v0.7 の改訂(2026-12-19。出典: タスク `20261219_complete_web_crawl_at_page_limit`(GitHub Issue #126)の要件定義 `agent_tasks/20261219_complete_web_crawl_at_page_limit/0000-requirements-definition.md`。同じタスクで追補した `connector/connector-web-v0.6.md`(以下 Web v0.6)・`connector/connector-interface-v0.5.md`(以下 interface v0.5)・`crawler-architecture-v0.8.md`(以下 architecture v0.8)・`crawler-module-structure-v0.9.md` に追従した):
  - **写した区分の変化**: Web の `max_pages` に達した列挙は `Failed` ではなく、打ち切って `Completed` にし、警告に記録する(確定。Web v0.6 の CW-K-36〜40、interface v0.5 の CI-K-16、architecture v0.8 の CA-K-26)。見つけた URL の数の上限(`max_pages` の 10 倍)は廃止し、見つけた URL の保持にも上限を置かない(確定。CW-K-36・41)。契約の改め方・判定・警告の名称は U2(2026-12-19)で承認された案で、確定として扱う(CW-P-79・82〜84、CI-P-22、CA-P-81)。
  - **変更した行**: 8章の「v0.6 での追記」の表の「Web 6.5(案 CW-P-20)」の行を、下の行に置き換える。表のほかの行は v0.6 のまま。

---

## 8章 「v0.6 での追記」の表の行の置き換え

| 出典 | 異常系 | 確認すること |
| --- | --- | --- |
| Web v0.6 6.5・6.8(確定 CW-K-36〜41・CW-P-79・82〜84)、interface v0.5 3.3 の 2a・9(確定 CI-K-16・CI-P-22)、architecture v0.8 3.3.1(確定 CA-K-26・CA-P-81) | `max_pages` への到達(見つけた URL の数は上限にしない) | `Failed` にせず、打ち切って `Completed`(`truncated_at_page_limit` = `max_pages`)。ジョブは `succeeded`(スキップなどがあれば `partially_succeeded`)で、`warnings` に `page_limit_reached`(`max_pages`)が残る。通常の成功と同じく削除の判断が行われ、上限の外の文書は期限の後に削除されうる(安全装置は働く)。ちょうど `max_pages` ページで辿り尽くしたときは警告を残さない。見つけた URL が `max_pages` の 10 倍を超えても失敗しない。見つけた URL は捨てない(保持の上限なし。Web v0.6 6.7)。上限以外の失敗(リトライの合計の超過など)は `Failed` のまま |
