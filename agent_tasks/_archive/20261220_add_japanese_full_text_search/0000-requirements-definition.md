# 20261220_add_japanese_full_text_search

GitHub Issue: [#130 日本語の全文検索に対応する(アナライザ・スキーマ・検索クエリの改善)](https://github.com/yfujita/loreley/issues/130)

本書は Issue #130 より範囲を絞っている(ユーザー指示。2026-12-20)。Issue と食い違う場合は本書を優先する。

## 背景・目的

日本語を中心とした社内文書のキーワード検索を改善する。kuromoji(単語単位)と 2-gram(部分一致の補完)のハイブリッドにする。まずは一般的な構成で対応する。

## 要件

### 現状(As-Is)

- 検索インデックスの `title`・`summary`・`content` は、アナライザ未指定の `text` 型で、OpenSearch の標準アナライザで解析している(`infra/opensearch/schema/search-index.json`)。
- 日本語の単語境界と表記揺れを扱えない。例えば「東京都」が「京都の観光」にもヒットする。
- Search API のクエリは、3 フィールド(重み 3:2:1)の `cross_fields` + AND に、フレーズ一致の加点を足したもの。標準アナライザを前提にした解釈である(Search API 設計 v0.2)。
- 検索インデックス設計 v0.11 と Search API 設計 v0.2(HO-74)は、日本語アナライザの対応を別タスクとしている。本タスクがその対応にあたる。

### あるべき姿(To-Be)

- `title`・`summary`・`content` を kuromoji と 2-gram の両方で解析し、単語単位の検索と、部分一致(型番・社内用語など)の補完ができる。
- 全角・半角、英字の大小文字の表記揺れを吸収する。
- 既存の英語検索を退行させない。

### 具体的にやること

- `analysis-kuromoji` と `analysis-icu` を入れた独自の OpenSearch イメージを用意する(OpenSearch 3.9.0。本体とプラグインのバージョンを一致させる)。Compose と結合テストで同じイメージを使う。
- `title`・`summary`・`content` のそれぞれに、Multi-fields で次の 2 つのサブフィールドを作る(`copy_to` は使わない)。
  - `.kuromoji`: ICU 正規化 + kuromoji(`search` モード)。トークンフィルタ(原形化、長音の正規化、品詞・ストップワードの除去など)は、kuromoji の一般的な構成にする。
  - `.bi`: ICU 正規化 + 文字 2-gram。空白と記号も含めて 2-gram を作る。2-gram の区切りに合わせた処理は Search API に持たせず、スキーマで扱う(2026-12-20 ユーザー指示)。
- ハイライト対象のフィールド(サブフィールドを含む)に `index_options: offsets` を設定する。
- Search API の検索クエリを、kuromoji の一致と 2-gram の一致を組み合わせる形に直す。アナライザが違うので、1 つの `cross_fields` にまとめない。フィールドをまたぐ AND、フレーズ加点、本文の `digest` は維持する。フィールドの重み(3:2:1)は変えない。
- `.kuromoji` はフレーズクエリとフレーズでないクエリ(全語の AND)の両方、`.bi` はフレーズクエリだけで検索し、boost で次の順に階段をつける。

  | 優先 | 対象 | クエリ |
  | --- | --- | --- |
  | 1 | `.kuromoji` | フレーズ |
  | 2 | `.kuromoji` | AND |
  | 3 | `.bi` | フレーズ |

  2026-12-20 ユーザー指示(`.bi` の AND をやめた)。boost はスコアの重み付けで、順を常に保証するものではない。
- `.bi` は検索語全体が連続して現れる場合にだけ一致する。語が離れている場合と、フィールドをまたぐ AND は、`.kuromoji` の一致で扱う。
- 検索語の上限を 100 コードポイントにする(Search API と Search View の両方)。
- 次は設計で決める: サブフィールドの元のフィールド(`title` など)の扱い、クエリの組み立て方と boost の値。

## 対象範囲

- OpenSearch の独自イメージ(新規)と `infra/opensearch/schema/search-index.json`
- `deploy/compose/compose.yaml`
- `apps/api/src/loreley_api/search/`(アナライザの変更と検索語の上限で直す必要がある範囲)
- `apps/web/src/search/`(検索語の上限だけ)
- テスト(`tests/integration/`、各アプリの単体テスト)と、必要に応じて CI(`.github/`)
- 関連する設計書と README

## スコープ外

- 既存環境の移行(`_reindex`、エイリアスの切り替え、移行手順)。リリース前のため考慮しない。
- 検索品質の評価セット・評価スクリプト・Recall@10 と MRR の測定。別に作る。
- 構成の比較(現行との比較、Sudachi、CJK Bigram、性能の比較)。
- ユーザー辞書・同義語辞書、サジェスト、読み仮名検索、ベクトル検索、リランキング

## 制約・前提条件

- 検索語(`q`)の上限は、256 から **100 コードポイント**に下げる(2026-12-20 ユーザー指示)。数え方(前後の空白を除き、NFC にした後)と、超過時のエラーは変えない。それ以外の Search API の外部契約は維持する。
- Search View と MCP Server に、日本語解析の固有の処理を持たせない。
- 検索インデックスの `dynamic: strict` と、`_source` に本文を含めて保持する方針を維持する。
- 既存の開発環境は、データを作り直して(`docker compose down -v` の後に再クロール)使う前提とする。

## 完了条件

- [ ] Compose と結合テストで、プラグイン入りの OpenSearch イメージを使い、新しい環境を初期化できる。
- [ ] 適当なローカルの文章を取り込んで、日本語の検索(単語の一致、活用形、全角半角、大小文字、日英混在)を確認している。「東京都」が「京都の観光」にヒットしないことを含む。
- [ ] kuromoji の単語の区切りに合わない部分一致が、2-gram でヒットする。`content.bi` だけがヒットした場合も、本文の該当箇所から `digest` が返る。
- [ ] 条件をそろえたテスト文書で、上の表の順に並ぶ(単語として一致する文書は、2-gram だけで一致するノイズより上位になる)。
- [ ] 上の確認を、自動テストに追加している。
- [ ] フィールドをまたぐ AND、フレーズ加点、`digest`、解析後 0 語、最大長の検索語が、既存の契約どおりに動く。
- [ ] 既存のテストが通る(長文の結合テストを含む)。
- [ ] 関連する設計書と README を更新している。

## 成果物

- プラグイン入り OpenSearch イメージの定義
- 検索インデックスのスキーマ(と、必要な場合は Search API の変更)
- 追加・更新したテスト
- 更新した設計書と README

## 補足・参考情報

- `docs/v0.x/system-design/opensearch/schema/search-index-v0.11.md`(4.1・5・7 章)
- `docs/v0.x/system-design/api/search/search-api-v0.2.md`(SAPI-K-12・K-20・K-22、HO-74)
- プロダクト設計 v0.24 の 8.2・8.3(評価セット)は、本タスクでは満たさない。
- 関連するコード: `apps/api/src/loreley_api/search/query/`、`tests/integration/api/test_80_search.py`
