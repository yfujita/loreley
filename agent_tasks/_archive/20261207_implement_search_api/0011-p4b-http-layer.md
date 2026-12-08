# 0011 P4b search の HTTP 層と入口

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P4b)。実装担当: code-implementer。検証: メインが再実行。

## 実施内容

- `search/schemas/{documents,sources,errors}.py`: 応答 DTO(S 3.4・4.2・5.2 の項目だけ。null 可は S 2.6)とエラー応答モデル。
- `search/routers/`: `request_input.py`(`read_search_request`・`read_fetch_request`・`reject_any_query`。EP ごとに 1 つの `Depends` で、`q`・`limit`・`offset`・`max_length` は `str`、`source_ids` は `list[str]` で受け、`parse_integer_notation` を生文字列ごとに呼び、`criteria.read_*_criteria` を 1 回呼んで違反を全て集める)、`api_errors.py`(`SearchApiError`・`ErrorCode`・ドメイン例外→応答の context manager `domain_errors_as_api_errors`・`error_responses`)、`documents.py`(`search_documents`・`fetch_document`)、`sources.py`(`list_search_sources`)。
- `search/app.py`(`create_search_app`・`SEARCH_API_PREFIX`。OpenAPI の調整を Admin から import せず複製)、`search/openapi_export.py`(`python -m loreley_api.search.openapi_export <パス>`。生成物はコミットしない)、`search/__init__.py` の入口 export。
- テスト: `tests/search/routers/`(8 ファイル+`s_examples.json`)、`tests/search/test_app.py`・`test_openapi.py`。既存テストの変更は `tests/architecture/test_http_rules.py`(期待ファイルに `search/app.py` を追加、空振り防止の確認に2件追加。追加のみ)と P3・P4a で作った `tests/search/{conftest,factories}.py` への追加。

## 判断・設計上の理由(契約には影響しない)

1. 入力の検査は FastAPI の `int` 検証を使わず、生文字列を criteria に渡す(S 2.4 の整数表記は自前の検証)。重複パラメータは Starlette の `get`(最後の値)、`source_ids` だけ `getlist`。
2. 未知パラメータ名は Admin と同じ `format_field_name_part` で整形し、同じ名前が複数回出ても `unknown_field` は 1 回(S に明記なし。Admin の `set` と同じ考え方)。
3. OpenAPI の `q` も `string` に直した(`anyOf[string,null]` だと型生成が `string | null` になるため)。`limit`・`offset`・`max_length` には `default` を足した。
4. `error_responses`(OpenAPI の `responses=`)は `routers/api_errors.py` に置いた(`ErrorCode` が routers にあり、schemas は base だけに依存するため)。
5. S の JSON 例(15 ブロック)は、設計書を読むテストにせず `s_examples.json` に写した(`docs/.*` は CI で何も実行しない規則のため、文書を読むテストは CI の依存表に載らない)。「S を直したらこのファイルも直す」と docstring に書いた。実挙動と S の食い違いはなかった。

## 観測(契約の変更なし。実装は変えず、テストで固定)

- **SAPI-U-12 (a) / SAA-U-9(結論)**: パーセント符号化された不正な UTF-8(`q=%FF%FE`)は Starlette が U+FFFD に置換する。エラーにも 500 にもならず、置換後の文字列が検索語になる(200)。`source_ids=%FF` は `source_ids[i]` の `format` で 400。孤立サロゲートの符号化(`%ED%A0%80`)も置換され JSON は壊れない。応答に値は出ない。
- **観測A(要記録)**: パーセント符号化されていない生の UTF-8 バイトは、Starlette が Latin-1 として復号して文字化けする(`curl '…/documents?q=経費'`)。ブラウザ・通常の HTTP クライアントは符号化するので通常は起きない。Search 側では直さない。将来の判断材料(Nginx・ASGI 側)として報告する。
- **観測B(要記録)**: `document_id` のパスに `%0A`(改行)を含めると、マウントの `.*` が改行を含められず、400 `invalid_request` ではなく JSON の 404 `not_found` になる(OpenSearch には届かず、値は応答に出ない)。Admin の `/api/admin/v1/sources/abc%0A` も同じ 404(Starlette `Mount` の挙動)。S 4.5 は 400 `document_id`/`format` を期待しうるが、読み取り専用で影響が小さく、Admin と同じ挙動なので現状許容とする(契約の変更・設計書の改訂は不要と判断。**最終報告でユーザーに伝える**)。

## 検証

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q`(メインが再実行) | 5051 passed(P4a 後の 4731 + 320。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 345 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/ main.py reading.py failure.py connection.py` | 空 |
| `python -m loreley_api.search.openapi_export <scratchpad>` | 成功。paths は `/documents`・`/documents/{document_id}`・`/sources`、operationId は `search_documents`・`fetch_document`・`list_search_sources`(Admin の `list_documents`・`list_sources` と重ならない) |
| 実装担当による変異確認 | 9 件(q をログに出す・整数を int() で読む・未知パラメータの順序・404 写像・retryable・digest を 1000 文字で切る・source_ids の重複排除・`source_ids[]`・503 の details に例外文字列)。全件検出し、元に戻して md5 一致を確認 |

## 満たした SC 13 の観点

13.1・13.5(各 EP の入出力、S 3.6・4.5 の対応表の全行、違反の並び、404・503・想定外の例外は 500、型・範囲の各ケース、重複・繰り返し・未知パラメータ、機密センチネルが 200・400・404・503・500 でアクセスログ・応答・ログ(DEBUG まで)に出ない)、13.2(S の JSON 例 15 ブロックとの往復、SEP-03 のキー集合、OpenAPI の構造・調整の冪等性・失敗後の再試行・書き出しの口)、13.6(漢字のみ・ひらがなのみ・カタカナ連続・空白なし ASCII の 1,500〜1,507 文字の断片が切られず JSON が壊れない。偽物の Reader の台本。実 OpenSearch での断片長は P6)、13.9(`test_http_rules` が `search/app.py`・`routers` を自動で対象にする)。

## 未対応事項・次にやること

- P5: `main.build_app` に `SubAppMount(SEARCH_API_PREFIX, create_search_app(...))` を足し、`BlockingRunner` を 1 つ共有、`SearchReaders` を既存の読み取りクライアントに結ぶ。`test_main.py`・`tests/server/test_search_openapi.py`・`test_blocking_isolation.py`。
