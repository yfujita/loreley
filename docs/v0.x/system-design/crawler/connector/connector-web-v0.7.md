# Web Connector 詳細設計書 v0.7(v0.4〜v0.6 への追補: 処理対象のログ)

- 版: v0.7
- 更新日: 2026-12-27
- 前版: `connector-web-v0.6.md`(変更しない。v0.4・v0.5 への追補)。v0.4・v0.5 も変更しない
- 本書の形: **追補**(v0.6 と同じ形)。Web Connector の設計は **v0.4・v0.5・v0.6・本書の 4 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。
- 節番号: 見出しの番号は v0.4 の節番号を指す。新しい節は 17.5。
- 出典: タスク `20261227_log_crawl_targets`(GitHub Issue #157)の要件定義 `agent_tasks/20261227_log_crawl_targets/0000-requirements-definition.md`(以下「0000」)と、ユーザーが承認した作業プラン `0002-work-plan.md`(以下「プラン」)の D2・D4・D5。
- v0.7 の改訂の要点:
  - 実際に送る要求ごとに、通信の開始前に URL の表示形を INFO で出す(列挙・取得・robots.txt・リトライの再送・リダイレクトの各段)。
  - 列挙の失敗を、確定時に 1 回だけ WARN で出す。
  - `DocumentRef.display_name`(interface v0.6 の 3.2)に URL の表示形を入れる。
- **列挙・取得の結果、判定表(8章)、リトライ、ペーシング、URL の表示形(10.2)は変えない**。
- 変更した節: 9.1、12.1、12.5、13.1、16章、17.5(新規)。

本書で使う区分: 「承認済みの案」は、2026-12-27 のプランの承認で承認されたもの(CW-P-85・86)。CW-P-87 は本書で補った細部で、2026-12-27 にユーザーが承認した。ほかは v0.6 の凡例のとおり。コードの行番号は main `e6ec6de` の時点。

---

## 9.1 への追記(`DocumentRef`)

- `display_name`(interface v0.6 の 3.2): `to_display_url(最終 URL)`(10.2 の表示形)。クエリだけが違う文書は同じ値になる(承認済みの案。CW-P-86)。

---

## 12.1 への追記(依存)

`transport` → `redaction` の依存が増える(12.5 の INFO のため)。`redaction` は `common` だけに依存するので循環しない(実装で確認した事実: `connectors/web/redaction.py` の import)。`transport` が URL を解釈しないこと(5.2・7.6。宛先は受け取った `RequestTarget`)は変わらない。表示形はログの文字列を作るだけで、接続先の決定に使わない。

---

## 12.5 への追記(ログ)

ロガー名 `loreley_crawler.connectors.web` と、v0.4〜v0.6 のログ(列挙の開始・終了、リトライ、その他の 4xx、頭打ち)の文言・水準・時点は変えない。行の先頭の `[job_id=… source_id=… stage=…]` は、既存のログも含めて `common` の `ContextLogger` が付ける(module-structure v0.10 の 4.11)。文言は日本語(既存に合わせる)。

| 水準 | 時点 | 文言(識別子の部分を除く) | 回数 |
| --- | --- | --- | --- |
| INFO | `transport.py:310`(`Transport._request_once`)の `Pacer.wait` が戻った直後、`DeadlineGuard` を作る前(名前解決・接続より前) | `要求を送る: <URL の表示形>` | 送る要求ごとに 1 回 |
| WARNING | 列挙が失敗したとき(`WebEnumerationStream.next()` が最初に例外を受けたとき) | `列挙に失敗した: url=<URL の表示形> reason=<分類名> detail=<説明文>` | 1 回。失敗後の `next()` の再送出では出さない |

### 要求の INFO(承認済みの案。CW-P-85)

- **1 要求 = 1 行**: 次のどれも、実際に要求を送るたびに 1 行出る。

  | 場合 | 出る行 |
  | --- | --- |
  | 列挙のページ、取得 | その URL |
  | robots.txt の取得 | robots.txt の URL |
  | リダイレクト | 転送元と、転送先の各段 |
  | 列挙中のリトライ(7.5)・`crawl` による取得のリトライ | 再送のたびに同じ URL |
  | 取得で、列挙中に保持した内容を使う(6.6) | 出ない |
  | robots で拒否、範囲外、転送の検査で拒否した転送先 | 出ない(要求しない) |

- **待ちの後に出す理由**: ペーシング・`Retry-After` の待ちの前に出すと、まだ送っていない要求を送ったように見える。中断(11章)は待ちの中で起きるので、中断した要求の行は出ない。
- **「リトライする」のログとの分担**: 既存の行は、失敗の理由と待ち時間。本書の行は、待ちの後に実際に再送したこと。重複ではないので両方残す。
- **接続先の検査で拒否する要求**: 検査は名前解決の後に `_exchange` の中で行うので、拒否する場合も行は出る(要求の処理は始めている。導出)。
- **出力の時間は期限に数えない**: `DeadlineGuard` の開始より前に出す。

### 列挙の失敗の WARN(承認済みの案。CW-P-86。細部も承認済み。CW-P-87)

- `url` は、frontier から取り出して処理中の URL の表示形(`to_display_url`)。**分類によらず必ず出す**。
  - 転送先や robots.txt の取得で失敗したときも、転送先・robots.txt でなく、取り出した URL を出す(判定表の「要求した URL」と同じ。`connectors/web/classify.py` の冒頭)。
  - ストリームが、`_visit` を始めるときに URL を 1 つ覚え、正常に終えたら消す。覚えていないときの失敗は `-`。
- `detail` は `ConnectorError.message`(8.5。固定文・HTTP の状態コード・型名・表示形の URL。512 文字まで)。同じ URL が `url` と重なることがあるが、項目をそろえることを優先し、説明文は変えない。
- `ConnectorError` でない例外は、`reason=connector_internal_error`、`detail` は `connectors.interface` の `to_connector_error` が作る説明文(型名と errno 名だけ)。説明文に対象が入らないので、対象は `url` で示す。
- `ConnectorInterrupted`(取り消し・所有権の喪失)と、`Exception` の派生でない例外では出さない。閉じた後の `next()`(契約外の呼び出し)でも出さない。
- 終了の INFO(「列挙を終えた(<型名>)…」)より先に出す。終了の INFO は、これまでどおり終わり方によらず 1 回出る。
- **WARN にしないもの**(0000「既存の正常な除外・404 等の扱いと、実際のエラースキップは区別する」): 列挙中の 404・410、robots の拒否、`noindex`、範囲外。件数は終了の INFO で分かる。起点の 404 などは列挙の失敗なので、上の WARN になる。
- 取得の失敗・原本サイズ超過の WARN は、Web では出さず `crawl` が出す(module-structure v0.10 の 4.5)。

例:

```text
INFO loreley_crawler.connectors.web [job_id=J source_id=S stage=enumerate] 要求を送る: https://example.com/docs/index.html
INFO loreley_crawler.connectors.web [job_id=J source_id=S stage=fetch] 要求を送る: https://example.com/a.pdf?…
WARNING loreley_crawler.connectors.web [job_id=J source_id=S stage=enumerate] 列挙に失敗した: url=https://example.com/x reason=enumeration_incomplete detail=アクセスする権限がない(HTTP 403): https://example.com/x
```

---

## 13.1 への追記(単体テスト)

| 対象 | 観点 |
| --- | --- |
| `transport`(CW-P-85) | 名前解決・接続が呼ばれた時点で、その URL の INFO がすでに出ている(応答しない相手でも対象が分かる)。待ちの途中で中断したとき、その要求の行が出ない |
| 行数(CW-P-85) | 通常・リトライ・リダイレクト・robots.txt の取得で、行の数と並びが、テスト用サーバが受けた要求の数と並びに一致する。保持した内容を使う取得・robots で拒否された URL では 0 行 |
| `enumeration` の WARN(CW-P-86・87) | 起点の失敗、範囲内のページの失敗(リトライが尽きた場合を含む)、想定外の例外で各 1 回。どの分類でも `url` に、要求した URL の表示形が入る(転送先・robots.txt で失敗したときも、取り出した URL)。処理中の URL がないときの失敗は `url=-`。`next()` を呼び直しても増えない。リトライで成功した列挙、中断、途中の `close()`、404・410・robots・`noindex`・範囲外だけの列挙では 0 回 |
| 漏洩しないこと | クエリの値・ユーザー情報・パスのパラメータ・応答の本文・例外のメッセージが、追加したログに出ない |
| `display_name`(CW-P-86) | URL の表示形になる。`external_id`・`locator` は変わらない |

直す既存のテスト: `apps/crawler/tests/connectors/web/test_enumeration.py:770`(`DocumentRef` の比較に `display_name` を足す)。

---

## 16章 への追記(他文書への追従改訂の一覧)

| 対象 | 改訂 | 状態 |
| --- | --- | --- |
| `connector-interface` | `DocumentRef.display_name`(3.2) | `connector-interface-v0.6.md` |
| `crawler-module-structure` | ログの文脈(4.11)、`crawl` の WARN(4.5)、R11 | `crawler-module-structure-v0.10.md` |
| `apps/crawler/README.md` | ログの節(module-structure v0.10 の 4.5「ログの読み方」) | 実装のフェーズで改訂する |

---

## 17.5 本書の判断(新規)

| ID | 区分 | 内容 | 本書 |
| --- | --- | --- | --- |
| CW-P-85 | 承認済みの案(プラン D2) | 実際に送る要求ごとに、`Pacer.wait` の直後・通信の開始前に、URL の表示形を INFO で出す。リトライの再送・リダイレクトの各段・robots.txt を含む。保持した内容を使う取得と、要求しない URL では出さない。既存の「リトライする」のログは残す | 12.5 |
| CW-P-86 | 承認済みの案(プラン D4・D5) | 列挙の失敗を、最初の失敗のときに 1 回だけ WARN で出す(分類と説明文)。正常な除外・404・410 は WARN にしない。`display_name` に URL の表示形を入れる | 9.1、12.5 |
| CW-P-87 | 承認済みの案(本書で補った細部。2026-12-27 にユーザーが承認) | 列挙の失敗の行に、分類によらず、処理中の URL の表示形(なければ `-`)を `url` として出す。`ConnectorError` でない例外は `reason=connector_internal_error` と型名・errno 名だけで出す。WARN は終了の INFO より先に出す | 12.5 |
