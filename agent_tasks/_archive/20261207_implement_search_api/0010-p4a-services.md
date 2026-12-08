# 0010 P4a search の services

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P4a)。実装担当: code-implementer。検証: メインが再実行。

## 実施内容

- `search/services/`(新規): `document_search.py`(SEP-01)、`document_fetch.py`(SEP-02)、`source_list.py`(SEP-03)、`unreadable_log.py`(SEP-01・02 共通の ERROR ログ)。
  - `DocumentSearchService.search`: `build_search_body` → `runner.run(CATEGORY_SEARCH, documents.search, body)`。`Failed` → `SearchUnavailableError`。`read_search_hit` が `UnreadableRecord` を返した行だけ除外して ERROR ログ。`total` は除外前。`limit`・`offset` を `SearchPage` に持たせる(続きの判定は S 2.6 の式で足りる。`base/models.py` は変更なし)。
  - `DocumentFetchService.fetch`: `documents.get(criteria.document_id, FETCH_SOURCE_INCLUDES)`。`Ok(None)` → `DocumentNotFoundError`、`Failed` → `SearchUnavailableError`、形の異常 → ERROR ログ 1 行 + `SearchUnavailableError`。
  - `SourceListService.list_sources`: `list_all` → `latest_by_source` → `count_by_source` を直列に `runner.run`、最初の `Failed` で打ち切り、①が 0 件なら②③を呼ばない。`record_id` 昇順。`connector_type`・`status` が読めない行だけ除外して ERROR ログ。未知の文字列は除外しない。`run_all` は使わない。
- `search/dependencies.py`(新規): `SearchReaders`・`SearchDependencies`・`build_search_dependencies(runner, readers)`(時計は受け取らない)。
- サービスは `routers`・`fastapi`・`starlette`・`common.http`・`criteria` を import せず、Reader と runner をコンストラクタ(キーワード専用)で受け取る。
- テスト: `tests/search/services/`(search 17・fetch 20・source_list 19)、`tests/search/test_dependencies.py`(6)、`tests/search/conftest.py`、`tests/search/factories.py` への追加、`tests/contract/test_search_admin_consistency.py`(17)。

## 判断・設計上の理由(契約には影響しない)

1. ログの書式: 文書は `search document has unreadable fields: outcome=excluded|rejected document_id=… source_id=…(読めないときは -) fields=a,b`、データソースは `search source has unreadable fields: outcome=excluded source_id=… fields=…`。固定文 + `%s` だけで、`extra`・`exc_info` なし。`SearchCriteria`・`FetchCriteria`・`DocumentContent`・`ScoredHit` はログ・例外・文字列に渡さない(0009 の申し送り)。例外は引数なしで送出し、メッセージは固定文。
2. SEP-02 のログの `document_id` は `criteria.document_id`(`mget` で渡した値で、返る `_id` と同じ)。
3. Admin との一致テストの範囲: 比較は `document_count`・`last_completed_at`・`last_crawl` の status・started_at・finished_at(SC 8.3 に沿う 11 データ)。**意図した違い 3 点は比較から外し、別テストで固定**: リース切れの `running`(Admin は `stalled=True`、Search は `running` のまま)、未知の `status`(Admin は null、Search はそのまま)、読めない `connector_type`・`status` の行(Admin は null、Search は除外)。
4. R-A の N-3(偽物の `documents.search` が `_source.excludes` を読まない): サービスのテストは台本(`inject`)でヒットを決め、本文は `build_search_body` と同一の辞書かどうかだけを見る。
5. アーキテクチャテストの調整は不要(許可表・`SEARCH_DIRECT_FILES` は P3 で入っていた。`test_logging_calls.py` は `rglob` で全ファイルを走査するので `search/services` のログは自動で対象)。

## 検証

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q`(メインが再実行) | 4731 passed(R-A 後の 4652 + 79。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 323 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/` | 空 |
| 実装担当による変異確認 | サービスと導出に 17 件。全件が落ちた(`last_completed_at` のミリ秒の丸めは当初生き残り、ミリ秒つきデータを足して解消) |

既存テストの変更: Admin のテスト・アーキテクチャテストの削除・変更行なし。変更は P3 で作った `tests/search/factories.py` への追加のみ。

## 満たした SC 13 の観点

13.1(SEP-01 の行の除外・`total` は除外前・ERROR ログの項目・未知の `index_status` を除外しない、SEP-02 の形の異常→503+ERROR・`extract_failed`、SEP-03 の直列・打ち切り・0 件・昇順・キー集合、`Failed`→`SearchUnavailableError`)、13.2(SEP-03 と Admin の一致+意図した違いの固定)、13.5(固定文の例外・ログと例外にセンチネルが出ない・`extra`/`exc_info` なし)、13.9(ログの AST 検査が自動で対象)。

## 持ち越し(P4b 以降)

- P4b: ルーターは `parse_integer_notation` を生文字列ごとに呼び、`unknown_fields` を渡す。SC 13.5 の「機密センチネルがアクセスログ・4xx 応答に出ない」(HTTP 層)、SC 13.6 の長い連続の digest(約 1,500 文字)、SAA-U-6、SAPI-U-12 (a)。

## 未対応事項・次にやること

- P4b(schemas・routers・app・dependencies の入口 export・openapi_export・test_http_rules の期待ファイル)を code-implementer に依頼する。
