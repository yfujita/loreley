# 0007 P2 infrastructure の documents_reader

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P2)。実装担当: code-implementer。検証: メインが再実行。

## 実施内容

- `ports.py`: `DocumentsReader` Protocol(`search(body)`・`get(document_id, fields)`)、`ScoredHit`(`document_id`・`source`・`score`・`highlight: tuple[str, ...]`)、`ScoredPage`(`total`・`hits`)を追加。
- `responses.py`: `_parse_search` の検証部(`timed_out`・`_shards`)を `_complete_search_body` に切り出した(例外の種類と順序は不変)。`parse_scored_search` を追加(`total` 必須・`relation: eq` でなければ形の異常、`sort` は読まない)。
- `documents_reader.py`(新規): `OpenSearchDocumentsReader(readonly, *, search_index_alias)`。`search` は `guarded_read("documents.search", "search_index", …)` + `parse_scored_search`。`get` は既存 `reading.fetch_documents`(`ids=(document_id,)`・`source_includes=fields`・`operation="documents.get"`)を再利用。`QueryRejectedError`・`guarded_search` は作らない。クエリは組み立てない。
- `__init__.py` の export、偽物(`InMemoryReaders.documents`・`OPERATIONS` に `documents.search`・`documents.get`)、Protocol 適合テスト、`READER_FILES` への登録(他のアーキテクチャテストは落ちなかった)。
- テスト: `test_documents_reader.py`(34 件。検索・取得・応答検証・`found=false`→`Ok(None)`・文書ごとの `error`→`Failed`・mget 失敗・400 のログ・値の混入なし・429 は `local_http_server` で呼び出し 3 回)、`test_responses.py` に `parse_scored_search`、偽物のテスト `test_in_memory_documents_reader.py`。既存テストの期待値の変更なし(`test_responses.py` の変更は ports の import の置き換えのみ)。

## 変更したファイル(apps/api)

- src: `infrastructure/opensearch/{ports,responses,__init__}.py`、`documents_reader.py`(新規)
- tests: `architecture/test_read_only_rules.py`、`fakes/{in_memory_readers,test_in_memory_readers_protocols}.py`、`fakes/test_in_memory_documents_reader.py`(新規)、`infrastructure/opensearch/{sample_responses,test_responses}.py`、`infrastructure/opensearch/test_documents_reader.py`(新規)

## 判断・設計上の理由(設計書に明記がなかった点。契約には影響しない)

1. **`ScoredHit.highlight` の読めない値**: `highlight`・`content` が無い/配列でない/一部が非文字列のときは、部分採用せず `()` にする(形の異常にして検索全体を失敗にしない)。SC 5.4・SD' 4.6 の「欠落・読めない値は `[]`」を、SD' 4.8 の `ScoredHit.highlight` の型(文字列の配列)に合わせてパーサ側で実現した。P3 の `digest_of` は正規化済みの文字列の列を受ける。
2. **`_score`**: `null`・キー無しは `None`、数値は `float`、bool・文字列は形の異常。
3. **`get` の `fields`** は `Sequence[str]`(None 不可)。
4. **偽物の `documents.search`**: `query`・`sort` は解釈せず、`refresh_search()` 後の文書を `document_id` 昇順で `from`/`size` の窓に切り、`content` を除く。意味のあるヒットは `behavior.inject` で台本にする。

## 検証(メインが再実行)

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q` | 4020 passed(P1 の 3946 + 74。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 263 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/ reading.py failure.py connection.py` | 空 |

## S1(429 由来の 503 の区別)に関する事実(P6 で実環境のログで確かめる)

- 既存の `failed_from_exception` の WARNING ログに `status=429` が出る(例: `opensearch read failed: operation=documents.get target=search_index kind=unavailable error=TransportError status=429`)。429 は opensearch-py で汎用の `TransportError` になるため `error` 欄では 5xx と区別できないが、`status` 欄で区別できる見込み。**ログ項目の追加は不要の見込み**(機密規則に触れない)。P6 の実環境で確認する。
- `opensearch` ロガーは本番設定で ERROR 以上に固定されるため、**再試行 1 回ごとの WARNING は出ない**。最終失敗だけが 1 行出る。再試行の途中の 429 は、アプリログでは見えない。P6 では、(a) 最終失敗の `status=429`(アプリログ)と、(b) 再試行を含む 429 の総数(OpenSearch 側の統計・ログ、またはテスト用の観測手段)を併用して区別する。(b) が既存の手段で取れなければ、その事実を記録し、ログの追加が必要ならユーザーに確認する(0004 S1)。
- 400 は再試行されず、呼び出しは 1 回。ERROR ログは `operation=documents.search status=400 error_type=…` だけ。

## 未対応事項・次にやること

- P3(search の純粋層)を code-implementer に依頼する。P3 は `ScoredHit.highlight` が正規化済みの `tuple[str, ...]` であることを前提にする。
