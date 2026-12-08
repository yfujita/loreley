# 0008 P3 search の純粋層

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P3)。実装担当: code-implementer。検証: メインが再実行。

## 実施内容

- `search/{base,criteria,query,derivation}`(HTTP 非依存)と `tests/search/` を実装した。services・schemas・routers・app・dependencies・openapi_export は P4 以降で未作成。
  - `base/`: `constants.py`(S 2.7 の数値・ID の正規表現)、`models.py`(frozen dataclass: SearchCriteria・FetchCriteria・SearchHit・SearchPage・DocumentContent・LastCrawl・SourceSummary・UnreadableRecord)、`violations.py`、`errors.py`
  - `criteria/`: `keyword.py`、`integers.py`(計画外の追加)、`search.py`、`fetch.py`
  - `query/`: `fields.py`、`filters.py`、`sorting.py`、`highlight.py`、`builder.py`(`build_search_body`)
  - `derivation/`: `values.py`(計画外の追加)、`digest.py`、`slice.py`、`document_view.py`、`source_summary.py`(Admin の導出は import せず複製)
- アーキテクチャテスト・契約テストを SD' 6章に沿って更新した(許可表は P4・P5 の行も先に入れた)。
- 変異確認(implementer 自身が実施): `search/query/builder.py` に違反 import を足し、`import fastapi`・`common.http`・`admin`・`random`・逆方向の `search.derivation` の 5 種がすべて検出された。元に戻した。

## 変更したファイル(apps/api)

- src: `src/loreley_api/search/` 配下(上記)
- tests(新規): `tests/search/{base,criteria,query,derivation}/` と `tests/search/factories.py`
- tests(既存の更新。SD' 3.2 の固定値): `architecture/dependency_rules.py`(`FEATURE_PACKAGES` に search、`SEARCH_SUBMODULES`・`SEARCH_DIRECT_FILES`、`module_of`、許可表、R-S1)、`architecture/test_dependency_rules.py`(期待辺・分類・admin⇔search 相互 import の負例・`search.services`→`common.http` の負例)、`architecture/test_derivation_purity_rules.py`(キーを相対パス化、4 ディレクトリ対象、キー数=ファイル数、Admin 10 ファイル不変)、`contract/test_schema_contract.py`(`search_bodies()`・`SORT_PSEUDO_FIELDS`・`multi_match.fields` 照合・highlight/offsets・`_source.excludes`・`EXPECTED_FIELD_TYPES`)
- 既存テストの削除・変更行: すべて SD' 3.2 の固定値と、それに伴う置き換え(`FEATURE_PACKAGES`、期待表の `main` に search、テスト名の改名 `test_health_admin_and_search_are_feature_packages`、`DERIVATION_DIRECTORY`→`PURE_DIRECTORIES`、`_collect` の sort 処理で `_score` を疑似フィールドとして除外する1行)。Admin の期待値の変更なし。

## 判断・設計上の理由(契約には影響しない)

1. `criteria/integers.py` を追加: HTTP の型違反(`limit=abc`)で limit が既定値のままになり `offset + limit` の範囲違反が余計に出るのを避け、S 2.4(「ともに単独で有効なときだけ検査」)を criteria 内で守る。整数は `-?[0-9]+` の fullmatch。19 桁超は ±2**64 に丸めて範囲違反にする(`int()` の桁数制限による `ValueError` を避ける)。type と range は片方だけ返す(SAM-U-1)。
2. `derivation/values.py` を追加: `read_str`・`read_bool`・`read_instant_text`・`read_choice` を1か所に集めた。
3. `unknown_fields` は criteria が受け、違反の並びを S 2.4 の順に一元化する。並べ替えキーは `(stage, param_rank, reason_rank, index)`(`source_ids[2]` は `[10]` より前)。`offset + limit` の横断違反は `offset` に付く(offset が最後のパラメータであることに依存)。
4. `source_ids` は重複排除せずクエリへ渡す(SC 4.7 は「どちらでもよい」)。50 件の上限検査では重複も数える。
5. S 4.2 の表: `extract_failed` は `content=None`・`total_length=None`。本文が文字列なら切り出す。未知の status で `content` が欠落/null なら「本文なし」の形。それ以外は unreadable。`index_status` が読めないときは `content` を判定しない。
6. SEP-03 の導出は Search 内に複製。`last_completed_at_of` は Admin と同一のロジック。違いは `connector_type`・`status` が読めないとき(Search は行を除外、Admin は null。S 2.6 のとおり)。
7. **空文字の `summary` は素通しにする(`None` にしない)**: S は `summary` を `string | null` とし、`_source` の値はそのまま見せる方針(SAPI-P-37)。Indexer は空白のみの要約を書かない(`processor.py:114-116`)ため実際には起きず、契約の型を変えないので、ユーザー確認は不要と判断した。R-A のレビューで妥当性も見てもらう。

## 持ち越し(P4 以降への申し送り)

- P4 のルーターは、`criteria` の `parse_integer_notation` を生文字列ごとに呼び、`unknown_fields` を渡す(SD' 4.3 と 4.6 の緊張を、criteria が整数表記判定を提供する形で解決した)。
- `UnreadableRecord` の `source_id` は、SEP-03 では record_id と同じ値。
- SAA-U-6(結合文字と `max_clause_count`)・SAPI-U-12 (a)(不正 UTF-8)は P4b・P6(実 OpenSearch が要るもの)に残す。静的検査 `len(SEARCH_FIELDS) * 256 + 1 < 1024`(769 < 1024)は入れた。

## 満たした SC 13 の観点

13.1(NFC・NFKC 非適用・全角空白のみの q・記号のみの q・256/257 コードポイント・サロゲートペア/結合文字の途中切断・offset の境界・空本文・`next_offset`)、13.7(DSL 風の文字列が構造を増やさず `multi_match.query` の値だけに現れる)、13.9(依存規則・純粋性)、加えて `zero_terms_query`・`highlight_query` の不在、呼び出しごとに新しい dict、機密値が `UnreadableRecord`・エラー repr に入らないこと、type/range の排他。

## 検証(メインが再実行)

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q` | 4628 passed(P2 の 4020 + 608。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 309 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/ reading.py failure.py connection.py` | 空 |

## 未対応事項・次にやること

- R-A レビュー(P2・P3 の範囲。開始 SHA から P3 完了コミットまで): code-reviewer → test-reviewer の順。
