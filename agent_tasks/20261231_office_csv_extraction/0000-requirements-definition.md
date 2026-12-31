# 20261231_office_csv_extraction

> ユーザーの指示(2026-12-31「Issue 178のタスクを作成して作業を実施して。本タスクはユーザー承認不要なので、PR作成まで実施して」)により、agent が Issue #178 の本文から作成した。本文は以下のとおり(見出しの階層は本文のまま)。

## 背景・目的

現在の Loreley で本文抽出に対応している形式は TXT、Markdown、HTML、PDF（拡張子は `.txt`、`.md`、`.markdown`、`.html`、`.htm`、`.pdf`）に限られている。

社内文書の検索および RAG の実用性を高めるため、利用頻度の高い Office Open XML 文書と CSV・TSV を、File System Connector と Web Connector の両方でクロール・検索できるようにする。

## 対応対象

| 形式 | 拡張子 | MIME Type | 本文抽出ライブラリ候補 |
| --- | --- | --- | --- |
| Word | `.docx` | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` | python-docx |
| Excel | `.xlsx` | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` | openpyxl |
| PowerPoint | `.pptx` | `application/vnd.openxmlformats-officedocument.presentationml.presentation` | python-pptx |
| CSV | `.csv` | `text/csv` | Python 標準ライブラリ |
| TSV | `.tsv` | `text/tab-separated-values` | Python 標準ライブラリ |

ライブラリは候補とし、抽出品質、保守性、ライセンス、依存関係、リソース使用量を確認して選定する。まずは既存の Python ベースのコンテナ構成を維持する方針とする。

## 対応内容

### Crawler

- File System Connector のデフォルト対象拡張子と MIME Type の対応表に追加する。
- Web Connector の対象 Content-Type と、Content-Type が不明・汎用的な場合の拡張子による補正を追加する。
- Office 文書はバイナリの原本を保持し、CSV・TSV は既存のテキスト系の文字コード処理を考慮する。
- 既存のクロール範囲、除外設定、robots、アクセス制御、原本サイズ上限を維持する。

### Indexer

- MIME Type ごとの本文抽出を追加する。
- Word は段落・表、Excel はシート名・セルの値、PowerPoint はスライド内のテキスト（表を含む）、CSV・TSV は行・列の内容を、検索や RAG で利用できるテキストとして抽出する。抽出順序、区切り、数式セルの扱い等の詳細は設計時に整理する。
- 既存の本文正規化、抽出後サイズ上限による切り詰め、ハッシュ計算、インデックス登録、要約生成の経路を利用する。
- 破損・暗号化などによって読めない文書は既存の `extract_failed` の扱いと整合させ、他の文書の処理を継続できるようにする。
- Office Open XML は ZIP コンテナであるため、展開後のサイズ、メモリ使用量、処理時間、外部参照・マクロを実行しないことなど、安全性を考慮する。
- 過去に `include_patterns` 等で登録され、本文抽出に失敗していた文書も、再クロールまたは既存の再登録手段で本文を取得できることを確認する。

### ドキュメント・テスト

- Crawler / Indexer の README、設計書、および該当する Admin View の説明・表示を更新する。
- 形式ごとの単体テスト（日本語、複数ページ・シート・スライド、表、破損ファイル、サイズ上限等）を追加する。
- File System / Web Connector それぞれの列挙・取得から Indexer への登録までの結合テストを追加する。
- 既存の TXT、Markdown、HTML、PDF の動作に回帰がないことを確認する。

## 受け入れ基準

- [ ] 5 拡張子が両 Connector の通常のクロールで取得・登録できる。
- [ ] 日本語を含むファイルの本文が OpenSearch の `content` に格納され、Search View / Search API で検索できる。
- [ ] 抽出した本文を既存の要約生成経路で利用できる。
- [ ] 不正・破損・過大なファイルに対して既存の失敗処理とサイズ制限を維持し、他の正常なファイルの処理を妨げない。
- [ ] 既存の対応形式・クロール設定・削除判定に回帰がない。

## 今回の対象外

- 旧バイナリ Office 形式（`.doc`、`.xls`、`.ppt`）
- JSON・一般的な XML ファイルの専用抽出
- 画像・スキャン PDF の OCR

必要に応じて別 Issue として扱う。

## 主な実装箇所

- `apps/crawler/src/loreley_crawler/connectors/filesystem/config.py`
- `apps/crawler/src/loreley_crawler/connectors/filesystem/fetch.py`
- `apps/crawler/src/loreley_crawler/connectors/web/content.py`
- `apps/indexer/src/loreley_indexer/documents/extraction/extractor.py`

