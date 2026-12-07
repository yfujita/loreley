# 0009 レビュー R-A(P2・P3。P1 を含む)

日付: 2026-12-07
プラン: 0002 5.1 R-A。比較基準: 開始 SHA `ef99555695920ae5368027078da944ba8c7a343b` から HEAD。
順序: code-reviewer → 指摘対応 → 再レビュー → test-reviewer(変異確認。他の作業と並行せず)→ 指摘対応 → 検証。

## code-reviewer(1回目): 要修正(Important 1・Nitpick 3)

- **[Important] 空文字の summary を素通しにする判断(0008 判断7)は S 2.6 の表に合わない**: 表は `summary` の空(`""`)を「持たない(空の要約は返さない)」とする。0008 の根拠(SAPI-P-37)の引用が不正確だった。→ 採用。`search/derivation/values.py` に `read_non_empty_str` を足し、`summary`・`url`・`path` の空文字を `null` に揃えた(検索ヒット・取得の両方)。`title` は空文字がありうる契約なのでそのまま。空白のみの文字列(`" "`)は変えない。
  - **観測できる挙動の変更(記録)**: `summary` の空文字は Indexer が書かないため実際には起きないが、`url`・`path` は Indexer の入力スキーマが `LooseText` で型だけを検査し(`apps/indexer/.../api/schemas.py:100,161-162`)、`search_document.py:67-70` が `is not None` で書くため、**空文字が実際に索引に入りうる**。S 2.6 の表の「空 = 持たない」に従い、通常のデータでも `url=""`・`path=""` は `null` で返る。
- [Nitpick・採用] `source_summary.py` の docstring を、Admin との違い2つ((a) 読めない `connector_type`・`status` は行を除外、(b) 未知の `status` の文字列はそのまま返す)に修正。
- [Nitpick・採用] `read_bounded_integer` が bool を整数として受けていたので、type 違反にした。
- [Nitpick・見送り] `EXPECTED_FIELD_TYPES` に Search の項目を足したため、Admin 本文の「宣言済み項目」検査が少し緩む件。SD' 6章 6 が「足す」と指示しているので設計書どおり。Admin の不変条件(`content`・`summary` を読まない)は `bodies_by_index()` に Search の本文を混ぜていないので弱まっていない。
- 確認済みで問題なし: 読み取り専用、`_complete_search_body` の切り出し(例外の種類・順序不変)、`fetch_documents` の再利用、クエリ dict、q の NFC と 256、切り出し、S 4.2 の表、違反の並びと type/range の排他、整数表記、HTTP 非依存、純粋性検査(Admin 10 ファイルが対象のまま)、機密。

## code-reviewer(再レビュー、b52e3d5): 指摘なし

## test-reviewer: 軽微な要修正(Important 1・Suggestion 3・Nitpick 3)

変異確認は約 180 件。生き残りで意味のあるものは 3 件(下の I-1・S-1・S-2)。作業ツリーは元に戻っていることをメインが `git status` で確認した。

- **[Important I-1・採用]** `read_search_criteria` 経由で q の NFC 後判定と 256 を検証するテストがなく、結線を `len(q) > 256` や `len(q.strip()) > 256` に変えても落ちなかった。→ NFD の「が」200 個(raw 400・NFC 後 200)・256 個・257 個、`"a"*256`、前後空白 10 個ずつ + `"a"*256` のテストを独立した期待値で追加。**メインが上記 2 つの変異を実際に当て、どちらも新しいテストで落ちることを確認し、元に戻した**(同じレビュアーによる再レビューの代わり。生き残りの変異 2 件を直接確かめたため)。
- [Suggestion S-1・採用] title・summary の `index_options: offsets` が契約テストで強制されていなかった(SC 13.2・773 行は 3 つとも text + offsets)。→ `multi_match.fields | {content}` の 3 項目で検査。title・summary から offsets を外すと落ちることを一時的な変異で確認し、戻した。
- [Suggestion S-2・採用] `last_completed_at_of` のテストのコメントを実際の弁別力(秒に丸めると落ちる)に合わせて修正。
- [Suggestion S-3・採用] SEP-03 の `description` の空文字: S 2.6 の表(空は「持たない」)に沿い、`read_non_empty_str` で読んで `null` に揃えた。`" "` はそのまま。テストで固定。
- [Nitpick N-1・採用] `{"hits":{"hits":"x"}}` のケースが `timed_out` 欠落で落ちていて hits の型不正を検証していなかったので、`timed_out: False` と `_shards` を足した。
- [Nitpick N-2・採用] `"highlight": null` を直接置くケースを `parse_scored_search` のテストに追加(結果は `()`)。
- [Nitpick N-3・P4a で留意]: 偽物の `documents.search` は `_source.excludes` を読まず `content` を固定で除外する。P4a のサービスのテストが body の excludes に依存しないようにする。

## 変更したファイル(R-A の指摘対応)

- src: `search/derivation/{values,document_view,source_summary}.py`、`search/criteria/integers.py`
- tests: `tests/search/derivation/{test_values,test_document_view,test_source_summary}.py`、`tests/search/criteria/{test_integers,test_search}.py`、`tests/contract/test_schema_contract.py`、`tests/infrastructure/opensearch/{test_documents_reader,test_responses}.py`

## 検証(メインが再実行)

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q` | 4652 passed(P3 の 4628 + 24。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 309 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/` | 空 |

R-A は完了(code-reviewer: 指摘なし、test-reviewer: Important 解消済み・Suggestion 採用済み)。

## P4a への申し送り

- `SearchCriteria`・`FetchCriteria`・`DocumentContent`・`ScoredHit` の dataclass の repr には q・document_id・本文・要約が入る。services・routers でログや例外メッセージに渡さない(SAA-K-6)。
- ルーターは `criteria` の `parse_integer_notation` を生文字列ごとに呼び、`unknown_fields` を渡す。
- `tests/contract/test_search_admin_consistency.py`(P4a)では、Admin との違い(未知の `status` の文字列、リース切れの `running`=stalled、読めない `connector_type`・`status` の行除外)を比較対象から外す。
- 偽物の `documents.search` は `_source.excludes` を読まない(N-3)。サービスのテストが body の excludes に依存しないこと。
- SC 13.6 の長い連続の digest(約 1,500 文字)、SAA-U-6・SAPI-U-12 (a) は P4b・P6 に残す。

## 未対応事項・次にやること

- P4a(search の services。code-implementer)に進む。
