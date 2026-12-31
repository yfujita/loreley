# Web Connector 詳細設計書 v0.9(v0.4〜v0.8 への追補: Office 文書と CSV・TSV)

- 版: v0.9
- 更新日: 2026-12-31
- 前版: `connector-web-v0.8.md`(変更しない。v0.4〜v0.7 への追補)。v0.4〜v0.7 も変更しない
- 本書の形: **追補**(v0.8 と同じ形)。Web Connector の設計は **v0.4〜v0.8 と本書の 6 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。
- 節番号: 見出しの番号は v0.4 の節番号を指す。新しい節は 17.7。
- 出典: タスク `20261231_office_csv_extraction`(GitHub Issue #178)の要件定義 `agent_tasks/20261231_office_csv_extraction/0000-requirements-definition.md`(以下「0000」)と、作業プラン `0001-work-plan.md`(以下「0001」)。外部情報の根拠は同タスクの `research/extraction-libraries.md`(以下「調査」)の 5。抽出の仕様は `indexer/indexer-architecture-v0.14.md`(以下 Indexer v0.14)の 4.5。
- v0.9 の改訂の要点:
  - 対象の MIME に、Word・Excel・PowerPoint(docx・xlsx・pptx)と CSV・TSV を加える。
  - 拡張子による補正に 5 件を加える。補正する条件は変えない。
  - CSV・TSV は、ほかのテキスト系と同じく UTF-8 に変換する。Office 文書は変換しない。
- **変えないもの**: 範囲・接続先の検査・robots・認証値の扱い、要求せずに除く拡張子(6.2。足した 5 件は含まれていない)、列挙で HTML 以外の本文を読まないこと、原本の上限、エラー分類、設定項目。
- 変更した節: 7.1、9.1、9.4、9.5、13.1、13.4、16章、17.7(新規)。

本書で使う区分: 「確定」は 0000(ユーザーが起票した Issue の本文)にある内容。「採用した案」は、0001 の決定と、本書で補った細部で、ユーザーの指示(承認は不要)に基づいて採用したもの。**個別の内容をユーザーが確認したものではない**。ほかは v0.6 の凡例のとおり。コードの事実は main `41b67b0` の時点。

本書で足す ID: CW-K-43(確定)、CW-P-95〜97(採用した案)。

---

## 7.1 の改め(`Accept`)

`Accept` を次の値にする(採用した案。CW-P-97)。実際のヘッダーは 1 行で送る。

```
text/html,application/xhtml+xml,text/plain,text/markdown,
application/pdf;q=0.9,text/csv;q=0.9,text/tab-separated-values;q=0.9,
application/vnd.openxmlformats-officedocument.wordprocessingml.document;q=0.9,
application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;q=0.9,
application/vnd.openxmlformats-officedocument.presentationml.presentation;q=0.9,
*/*;q=0.1
```

- 足した 5 件を `q=0.9` にする理由: 同じ URL で HTML と CSV などを出し分けるサイトで、HTML を優先させるため。HTML でなければリンクを辿れない。
- 別名(9.4)は載せない。

## 9.1 の改め(`size_hint`)

「文字コードを変換しない MIME(`application/pdf`)」を、「文字コードを変換しない MIME(`application/pdf` と Office の 3 件)」に改める。`Content-Encoding` がなく `Content-Length` があれば、その値を返す。CSV・TSV は変換で大きさが変わるので、`None`。

## 9.4 の改め(`mime_type`)

**対象の MIME と写像**に、次を加える(5 件の正式な値は確定。CW-K-43。別名は採用した案。CW-P-95)。

| `Content-Type` の基準 MIME | `mime_type` |
| --- | --- |
| `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | 同じ |
| `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | 同じ |
| `application/vnd.openxmlformats-officedocument.presentationml.presentation` | 同じ |
| `text/csv` | 同じ |
| `application/csv`、`text/comma-separated-values`(別名) | `text/csv` |
| `text/tab-separated-values` | 同じ |

**拡張子による補正**に、`.docx`・`.xlsx`・`.pptx`・`.csv`・`.tsv` を加え、それぞれ上の正式な値にする(確定。CW-K-43)。補正する条件は変えない: `Content-Type` がない・`application/octet-stream`・`text/plain` のときだけ。

| 例 | 結果 |
| --- | --- |
| `/a.csv` が `application/octet-stream`(nginx の既定。調査 5) | `text/csv` |
| `/a.csv` が `text/plain` | `text/csv`。これまでは `text/plain` で登録していたので、次のクロールで `updated` になる |
| `/a.docx` が `text/html`(ログイン画面・エラー画面など) | `text/html`(申告に従う。変えない) |
| `/a.docx` が `application/zip`、`/a.csv` が `application/vnd.ms-excel` | 対象外(採用した案。CW-P-96) |
| `/download?id=1` が `application/octet-stream` で、ファイル名が `Content-Disposition` にだけある | 対象外(変えない) |

- CW-P-96 の理由: サーバの応答としての一次情報が見つからず(調査 5)、条件を増やすと補正の規則が 2 種類になる。該当するサイトは、サーバの設定で正式な MIME を返せば取り込める。README の制約に書く。

実装の箇所: `connectors/web/content.py` の `_MIME_TYPES_BY_CONTENT_TYPE`・`_MIME_TYPES_BY_EXTENSION`・`_TEXT_MIME_TYPES`・`size_hint_of`、`connectors/web/transport.py` の `_ACCEPT`。

## 9.5 の改め(文字コードの変換)

変換の対象に `text/csv` と `text/tab-separated-values` を加える(確定。CW-K-43。0000 の「CSV・TSV は既存のテキスト系の文字コード処理を考慮する」)。決定の順序は `text/plain` と同じ(HTML の meta の判定はしない)。Office の 3 件は、受信したバイト列(`Content-Encoding` の展開後)をそのまま原本にする。

- UTF-16 の BOM で始まる CSV・TSV は、Web では読め、File System では読めない。v0.4 の 9.5 にある既存の差と同じ。

---

## 13.1 への追記(単体テスト)

| 対象 | 観点 |
| --- | --- |
| `content`(`mime_type`) | 9.4 の 2 つの表の全行。`; charset=` つき・大文字の `Content-Type`。拡張子の大文字。クエリの中の拡張子では補正しない |
| `content`(変換) | CP932・UTF-16(BOM)の CSV が UTF-8 になる。CSV の中の `<meta charset>` は判定に使わない。Office 文書のバイト列は変わらない |
| `content`(`size_hint`) | Office の 3 件は `Content-Length` の値、`Content-Encoding` があれば `None`。CSV・TSV は `None` |
| `transport` | `Accept` が 7.1 の値 |
| `enumeration` | Office 文書・CSV の本文を列挙中に読まない。`X-Robots-Tag: noindex` のものは文書にしない |

## 13.4 への追記(Integration Test)

5 形式を置いたテスト用サイトをクロールし、日本語の本文が検索できることを確かめる。`application/octet-stream` で返す `.xlsx` と、CP932 の `.csv` を含める。

## 16章 への追記(他文書への追従改訂の一覧)

| 対象 | 改訂 | 状態 |
| --- | --- | --- |
| `indexer-architecture` | 4.2・4.5。`text/csv`・`text/tab-separated-values` も UTF-8 に変換して送ること | `indexer-architecture-v0.14.md` |
| `connector-interface` | 4章の `mime_type` の語彙。対応する MIME の一覧の正本を Indexer v0.14 の 4.5.1 にする | `connector-interface-v0.8.md` |
| `product-design` | 4.1(文字コード)など | `product-design-v0.29.md` |
| `apps/crawler/README.md` | 対象の形式、補正の条件と制約、既存のデータソースへの影響 | 実装のフェーズで改訂する |

---

## 17.7 本書の判断(新規)

### 確定

| ID | 内容 | 出典 |
| --- | --- | --- |
| CW-K-43 | 対象の Content-Type に docx・xlsx・pptx・CSV・TSV を加え、不明・汎用的な Content-Type のときは拡張子で補正する。Office 文書は原本のバイト列を保ち、CSV・TSV は既存のテキスト系の文字コードの変換に含める。範囲・除外・robots・アクセス制御・原本の上限は変えない | 0000 の「対応内容」 |

### 採用した案

| ID | 内容 | 本書 | 代わりの案 |
| --- | --- | --- | --- |
| CW-P-95 | CSV の別名 2 件を `text/csv` に読み替える | 9.4 | 別名のまま Indexer に送る。Indexer にも対応表が要る |
| CW-P-96 | `application/zip`・`application/vnd.ms-excel` は、拡張子があっても補正しない | 9.4 | 拡張子を限って補正する。必要な事例が出てから足す |
| CW-P-97 | 足した 5 件を `Accept` に `q=0.9` で載せる | 7.1 | 載せない。`*/*;q=0.1` に当たるが、対応する形式を正しく伝えられない |
