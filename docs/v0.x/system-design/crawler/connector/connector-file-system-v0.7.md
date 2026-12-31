# ファイルシステムコネクタ設計書 v0.7(v0.4〜v0.6 への追補: Office 文書と CSV・TSV)

- 版: v0.7
- 更新日: 2026-12-31
- 前版: `connector-file-system-v0.6.md`(変更しない。v0.4・v0.5 への追補)。v0.4・v0.5 も変更しない
- 本書の形: **追補**(v0.6 と同じ形)。FS Connector の設計は **v0.4〜v0.6 と本書の 4 つを組で読む**。食い違うところは、新しい版を優先する。本書にない節は、それを持つ最も新しい版のまま。見出しの番号は v0.4 の節番号を指す。
- 出典: タスク `20261231_office_csv_extraction`(GitHub Issue #178)の要件定義 `agent_tasks/20261231_office_csv_extraction/0000-requirements-definition.md`(以下「0000」)と、作業プラン `0001-work-plan.md`(以下「0001」)。抽出の仕様は `indexer/indexer-architecture-v0.14.md`(以下 Indexer v0.14)の 4.5。
- v0.7 の改訂の要点: 既定の拡張子と MIME の対応表に、`.docx`・`.xlsx`・`.pptx`・`.csv`・`.tsv` を加える。
- **変えないもの**: `connector_config` の項目と検証、走査の規則、パターンの構文、取得の手順(原本は変換せずそのまま渡す)、原本の上限、エラー分類。
- 変更した節: 2.1、2.4、5.2、10章(#1 を改め、#42〜#44 を追加)、11.2、11.3。

本書で使う区分: 「確定」は 0000(ユーザーが起票した Issue の本文)にある内容。「採用した案」は、0001 の決定と、本書で補った細部で、ユーザーの指示(承認は不要)に基づいて採用したもの。**個別の内容をユーザーが確認したものではない**。ほかは v0.4 の凡例のとおり。コードの事実は main `41b67b0` の時点。

本書で足す ID: CFS-K-12(確定)、CFS-P-42・43(採用した案)。

---

## 2.1 の改め(既定の拡張子)

**既定の拡張子**(確定。CFS-K-3・CFS-K-12): `.txt`、`.md`、`.markdown`、`.html`、`.htm`、`.pdf`、`.docx`、`.xlsx`、`.pptx`、`.csv`、`.tsv`。固定の集合で、設定項目にしないこと(CFS-P-2)は変えない。

- 設定画面の説明に示す既定の拡張子も、この 11 件にする(`ui-design/admin/sources-v0.8.md`)。
- 一部の形式を取り込みたくないときは、`exclude_patterns` を使う(例: `**/*.csv`)。

**Office の一時ファイル**(採用した案。CFS-P-43): Office が編集中に作る `~$報告書.docx` のようなファイルは、既定では除かない。共有に残っていれば列挙され、Indexer で `extract_failed` になる。除くには `exclude_patterns` に `**/~$*` を書く。README に例を載せる。

- 既定で除かない理由: 要件にない。`~$` で始まる正当なファイルを黙って除くことになる。

## 2.4 への追記(既存のデータソースへの影響。導出)

設定を変えなくても、次のクロールから、足した拡張子のファイルが対象になる。

- 新しく列挙された文書は `created` として登録される。削除の判定には影響しない(列挙が増えるだけで、既存の文書は減らない)。
- 要約が有効なら、足した形式の本文も LLM に送られる。取り込みたくなければ、更新の前に `exclude_patterns` を設定する。README と PR に書く。
- `include_patterns` で同じ拡張子を足していた場合、設定は残してよい(重ねても列挙は 1 回)。`application/octet-stream` で `extract_failed` だった文書は、次のクロールで正式な `mime_type` になり、本文が入る(Indexer v0.14 4.3)。

## 5.2 の改め(MIME 対応表)

次の行を加える(確定。CFS-K-12)。拡張子との対応の正本は本節、Indexer が抽出できる MIME の一覧の正本は Indexer v0.14 の 4.5.1(`connector-interface-v0.8.md` 4章)。

| 拡張子 | `mime_type` |
| --- | --- |
| `.docx` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` |
| `.xlsx` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` |
| `.pptx` | `application/vnd.openxmlformats-officedocument.presentationml.presentation` |
| `.csv` | `text/csv` |
| `.tsv` | `text/tab-separated-values` |

- CSV・TSV の文字コードは、txt と同じく Indexer が判定する(UTF-8、CP932)。Excel の「Unicode テキスト」で保存した UTF-16 のファイルは `extract_failed` になる(採用した案。CFS-P-42)。FS は原本を変換しない規則を保つため。
- `.docm`・`.xlsm`・`.pptm`・`.doc`・`.xls`・`.ppt` は対象外のまま。包含パターンで足すと `application/octet-stream` になり、`extract_failed` になる(CFS-P-16)。

実装の箇所: `connectors/filesystem/config.py` の `DEFAULT_EXTENSIONS`、`connectors/filesystem/fetch.py` の `_MIME_TYPES_BY_EXTENSION`。

---

## 10章 への追記(テスト観点)

| # | 観点 | 期待 |
| --- | --- | --- |
| 1(改め) | 既定の拡張子 | 2.1 の 11 件(大文字の `.DOCX` を含む)だけが返る。`.doc`・`.xlsm`・拡張子なし・`a.tar.gz` は返らない |
| 42(新規) | MIME 対応表 | 5.2 の 5 行。`DEFAULT_EXTENSIONS` と対応表の拡張子の集合が一致する |
| 43(新規) | 原本 | `.docx`・`.csv`(CP932)の `content` が、ファイルのバイト列と同じ |
| 44(新規) | 一時ファイル | `~$a.docx` は既定で返り、`exclude_patterns` の `**/~$*` で返らない |

既存の単体テストで `.docx` を対象外の拡張子の例に使っている箇所(`test_enumeration.py`・`test_target_logging.py`)は、`.rst` などに替える。

結合テスト: CIT-20 の「取り込まれない」例(`ignored.csv`)を、対象外の拡張子のファイルに替える。5 形式が、列挙・取得・登録を経て検索できることを確かめるケースを足す。

---

## 11.2 への追記(確定)

| ID | 内容 | 出典 |
| --- | --- | --- |
| CFS-K-12 | 既定の拡張子と MIME 対応表に、docx・xlsx・pptx・csv・tsv を加える。CFS-K-1 の「Office は次版」と、CFS-K-3 の既定の拡張子の一覧だけが改まる | 0000 の「対応対象」「対応内容」 |

## 11.3 への追記(採用した案)

| ID | 内容 | 本書 | 代わりの案 |
| --- | --- | --- | --- |
| CFS-P-42 | UTF-16 の CSV・TSV は `extract_failed` のままにする | 5.2 | FS で UTF-8 に変換する。txt と扱いが変わり、原本を変えない規則も崩れる |
| CFS-P-43 | `~$` で始まる一時ファイルを既定で除かず、`exclude_patterns` の例を README に載せる | 2.1 | 既定で除く。要件にない規則が増える |
