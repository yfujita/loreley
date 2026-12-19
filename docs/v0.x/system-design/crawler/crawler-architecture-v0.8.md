# Crawler アーキテクチャ設計書 v0.8(v0.7 への追補: 上限で打ち切った列挙の警告)

- 版: v0.8
- 更新日: 2026-12-19(v0.7 は 2026-12-18)
- 前版: `crawler-architecture-v0.7.md`(変更しない。v0.7 の前版は `crawler-architecture-v0.6.md`)
- 本書の形: **追補**(`connector/connector-web-v0.5.md` と同じ形)。Crawler のアーキテクチャは **v0.7 と本書を組で読む**。本書と v0.7 が食い違うところは本書を正とする。本書にない節は v0.7 のまま。見出しの番号は v0.7 の節番号を指す(v0.7 の節番号は変わらない)。
- 出典: タスク `20261219_complete_web_crawl_at_page_limit`(GitHub Issue #126)の要件定義 `agent_tasks/20261219_complete_web_crawl_at_page_limit/0000-requirements-definition.md`(以下「0000」)。Connector 側は `connector/connector-interface-v0.5.md`(以下 interface v0.5)の 3.3 の 2a・9、`connector/connector-web-v0.6.md`(以下 connector-web v0.6)の 6.8。
- v0.8 の改訂の要点:
  - 列挙が上限で打ち切った `Completed`(interface v0.5 3.3 の 2a・9)を受けたら、ジョブ記録の `warnings` に `page_limit_reached` を記録する(確定。記録することは CA-K-26、名称・項目・位置は CA-P-81)。
  - 打ち切った `Completed` は、警告のほかは通常の `Completed` と同じに扱う(4.5 の手順 11 以降・6.4・7.5〜7.7 を変えない)。Indexer への終了通知と Indexer の削除判断は変えない。
- 変更した節: 3.3.1(警告コード)、4.5(手順 10)、4.6(列挙の終わり方の注記)、12章(テスト観点)、13.2(CA-K-26)、13.3(CA-P-81)。**他の節・ID は v0.7 のまま**。

区分の凡例は v0.7 のとおり。本書で足す ID: CA-K-26(確定)、CA-P-81(U2(設計の承認。2026-12-19。作業記録 `0008-u2-approval.md`)で承認された案。**確定として扱う**。ID は付け替えない)。

---

## 3.3.1 への追記(警告コード `page_limit_reached`)

- v0.7 の「`warnings` の形式」(CA-P-73)の警告コードの一覧に、`page_limit_reached`(`max_pages`。4.5 の手順 10。v0.8。名称と項目は CA-P-81)を加える。
- **`page_limit_reached`**(v0.8。確定。記録することは CA-K-26、名称・項目は CA-P-81。connector-web v0.6 6.8.4): 列挙が `Completed` で終わり、`Completed` の `truncated_at_page_limit`(interface v0.5 3.3 の 9)が `null` でないとき、`{"code": "page_limit_reached", "max_pages": 値}` を 1 件記録する。`null` のときは記録しない。観測のための警告で、ジョブの status・終了通知・削除の挙動を変えない(他の警告と同じ。打ち切った回も削除を行うことは確定。CA-K-26)。FS は常に `null` なので記録されない。
- 同じ `Completed` に `secret_url_excluded_count` も 1 以上で載っているときは、両方を記録する。追加の順は `page_limit_reached` → `secret_urls_excluded`(確定。CA-P-81。打ち切りの方が、管理者が対処を要する度合いが高いため。`warnings` の件数の上限(11章)に当たったときに先に残る)。

## 4.5 への追記(手順 10)

v0.7 の手順 10 の文末に、次を加える。

> 列挙が `Completed` を返した時点で、`truncated_at_page_limit`(interface v0.5 3.3 の 9)が `null` でなければ、警告 `page_limit_reached` を `warnings` に加える(3.3.1。v0.8。確定。記録することは CA-K-26、位置と順は CA-P-81)。

- 手順 11(登録結果の確定・記録の整理・終了通知)は、打ち切った `Completed` でも変えない(確定。connector-web v0.6 の CW-P-84。0000 の「上限に達した回も、通常の成功と同じように削除を行う」)。上限の外の文書は今回列挙されないので、スキップ記録・原本サイズ超過記録は 6.4 の規則で消え、文書は Indexer の期限の判断で削除されうる(確定。CA-K-26)。

## 4.6 への追記(列挙の終わり方)

v0.7 の「列挙が `Failed` になったら、以降のチャンクは処理しない」の箇条の前に、次を加える。

- 列挙の終わり方は `Completed`(上限で打ち切ったものを含む。interface v0.5 3.3 の 2a)か `Failed` の 2 つで、共通処理の扱いは v0.7 のまま。上限で打ち切ったことによって、チャンク処理・`last-seen`・取得・登録の流れは変わらない(打ち切りは Connector の中で起き、共通処理には `Completed` の項目として届くだけ)。

## 12章 への追記(テスト観点)

| 出典 | 異常系・観点 | 確認すること |
| --- | --- | --- |
| 3.3.1・4.5(確定 CA-K-26・CA-P-81) | 列挙が上限で打ち切った `Completed` を返す | `warnings` に `{"code": "page_limit_reached", "max_pages": 値}` が 1 件残る。`truncated_at_page_limit` が `null` なら残らない。ジョブは通常の `Completed` と同じく `succeeded`(スキップなどがあれば `partially_succeeded`)になり、終了通知(`enumeration_completed`)の内容は打ち切らない場合と同じ形。`secret_urls_excluded` と同時に載るとき両方が残り、`page_limit_reached` が先。FS は記録されない |
| interface v0.5 3.3 の 9(確定 CI-P-22) | `Completed` の `truncated_at_page_limit` の形の違反(0・負・真偽値・整数以外) | `connector_internal_error`(source)で `failed`(`enumeration_failed`)。何も削除しない |

## 13.2 への追記(確定)

| ID | 内容 | 出典 |
| --- | --- | --- |
| CA-K-26 | 列挙が `max_pages` に達して打ち切った回も、ジョブを成功として扱い(列挙の失敗にしない)、上限に達したことをジョブの結果(ジョブ記録)に記録して Admin View で分かるようにする。上限に達した回も通常の成功と同じように削除を行う(上限の外の文書が期限の後に削除されることを許容する。安全装置は働く)。Indexer への終了通知と Indexer の削除判断は変えない | 0000 の確定事項(削除)・あるべき姿・制約(2026-12-19 のユーザー回答、Issue #126)。connector-web v0.6 の CW-K-36・39・40、interface v0.5 の CI-K-16 |

## 13.3 への追記(U2 で承認された案。2026-12-19。確定として扱う)

| ID | 内容 | 本書 |
| --- | --- | --- |
| CA-P-81 | (v0.8。U2 で承認。connector-web v0.6 の CW-P-83)警告コード `page_limit_reached`(項目 `max_pages`。値は `Completed` の `truncated_at_page_limit`)。列挙が `Completed` を返した時点(`crawl` の列挙の読み取りの `Completed` の分岐。`secret_urls_excluded` と同じ位置)で、値が `null` でなければ 1 件記録する。同時に載るときは `page_limit_reached` を `secret_urls_excluded` より先に加える。代わりの案: ジョブ記録に専用の項目を足す(Admin API・OpenAPI・型の生成まで変更が広がる) | 3.3.1、4.5 |
