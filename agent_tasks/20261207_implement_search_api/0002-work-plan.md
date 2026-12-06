# 0002 作業プラン: Search API(SEP-01〜03)の実装

日付: 2026-12-07
作成: planner(メインが保存)。ユーザー承認待ち。
入力: 0000、0001(Q1〜Q3 の回答)、設計書 S(`search-api-v0.1.md`)・SC(`search-api-architecture-v0.1.md`)・SD'(`search-api-module-structure-v0.1.md`)、既存の `apps/api`、Admin API 実装タスクのプラン(`agent_tasks/_archive/20261123_implement_admin_api/0002-work-plan.md`)

## 1. 目的とゴール

`apps/api` に Search API(`/api/search/v1` の SEP-01 `GET /documents`・SEP-02 `GET /documents/{document_id}`・SEP-03 `GET /sources`)を、設計書 S・SC・SD' のとおりに実装する。あわせて、単体・契約・アーキテクチャのテスト、結合シナリオ、README の更新を行う。

### 受け入れ基準(0001 Q3 を具体化)

1. **単体テストと静的検査**: `cd apps/api` で `uv run pytest`・`uv run ruff check`・`uv run ruff format --check`・`uv lock --check` がすべて通る。
   - Admin の既存テストは期待値を変えずに通る。例外は SD' 3.2 の固定値の更新だけ: `tests/architecture/*` の許可表・`READER_FILES`・期待ファイル、`test_derivation_purity_rules.py` のキーを相対パスにする変更、`tests/contract/test_schema_contract.py`、`tests/fakes/in_memory_readers.py`、`tests/api_config.py`、`tests/common/test_concurrency.py`。
   - `git diff <開始SHA> -- apps/api/src/loreley_api/admin/` が空であること。
2. **SD' 7.1 のテストがそろっている**: `tests/search/`(base・criteria・query・derivation・services・routers・test_app・test_openapi)、`contract/test_search_admin_consistency.py`、`infrastructure/opensearch/test_documents_reader.py`、`server/test_search_openapi.py`、`test_blocking_isolation.py` への追加、`test_main.py`・`test_config.py` への追加。SC 13.1〜13.7・13.9 の観点が SD' 7.3 の対応表どおりに置かれ、各フェーズの作業記録に満たした観点を書く。
3. **結合テスト**: `tests/integration/api/` に Search のシナリオ(合成文書の直接投入+実パイプラインのスモーク1本。SC 13.3)を足し、ローカルで `scripts/run-api-integration-test.sh` を全件実行して通す。既存の AIT もすべて通る。実行前に 9200 などのポートの占有を確認し、他のコンテナは止めない。IT ディレクトリの ruff 検査(CI と同じもの)も通る。
4. **実測の記録**: 5 MiB 級文書・429・`limit=100` の最悪ケース・`search` 区分とプールの取り合い(HO-83、SAA-U-4・5)を手元で実測し、`docs/v0.x/test-results/` に記録する。合否基準なし、CI に載せない。
5. **README の更新**: `apps/api/README.md`(HO-92・I-160)。Search API の提供・3 EP の表・参照先の版の更新・`OPENAPI_ENABLED` を共通の区画へ移す・Search の OpenAPI の書き出し方法。
6. **PR と CI**: PR を作り、`ci-result` の成功を確認する。マージはユーザーが行う。
7. **作業記録**: 実装時に確認した事項(10 章)と、案と違う形にした箇所を作業記録に残す。
8. **レビュー**: 5.1 のレビューと 7 章のタスクレビューが「指摘なし」または Critical / Important 解消済み。

## 2. 確定事項・前提

### 2.1 確定事項(0001 から。再確認しない)

- 範囲: 3 EP と付随物。MCP Server・Search View は範囲外。
- 契約: S 2〜5 章・8.2・8.3 のとおり。
- 構成: `search` パッケージ新設、`search` と `admin` は相互に import しない、Admin のコードは変えない、読み取りクライアントは Admin と共有し `search` 区分(上限16)を新設、環境変数は足さない、`ApiConfig.openapi_enabled` を足す、OpenAPI は書き出しの口だけ(生成物はコミットしない、CI は変えない)、SEP-03 の導出は Search 内に複製し契約テストで Admin と一致させる、`ReadOnlyOpenSearch`・`reading.py`・`failure.py`・`connection.py` は変えない。
- 失敗の写像: OpenSearch 読み取り失敗は 400 を含め 503 `unavailable`(`retryable=true`)。429 は既存クライアントで2回再試行。部分結果なし。一覧行で非 null 項目が読めなければ行を除外して ERROR ログ。SEP-02 は 503 と ERROR ログ。
- 設計書の「案」: 案どおり実装し、本プランの承認でまとめて承認(3 章)。案と違う形が必要なら作業記録に残す。契約に関わる変更のときだけユーザー確認。設計書改訂(v0.2)は契約に関わる食い違いが出たときだけ `system-designer`。
- Indexer は変えない。SAPI-U-13(`title` の NFC)は確認・報告のみ。HO-73〜82・85・88・89・91・93 は対応しない。HO-90 は実装後に確認し作業記録に残す。

### 2.2 前提(本プランの承認をもって確定)

1. **ブランチ**: `main` から `feature/20261207-implement-search-api` を作る。開始 SHA は P0 で記録(現時点の `main` は `ef99555`)。`main` へ直接 push しない。
2. **コミット**: フェーズごとに1コミット以上。レビュー指摘への対応は別コミット。`agent_tasks/20261207_implement_search_api/` の作業記録も同じブランチでコミット。
3. **PR**: 1本(6 章)。
4. **結合テストの扱い**(SAM-U-5。決定内容は結合テストの README に書く)
   - 新規 `tests/integration/api/test_80_search.py`。障害系(`test_90_*`)の前に置く。シナリオ ID 接頭辞は `SIT-nn`。
   - Search の障害系: 新しい停止・再起動の周回は増やさず、**既存の AIT-92(OpenSearch 停止)の停止区間に Search の EP の 503 `retryable=true` 確認を足す**。Admin 側の期待値は変えない。
   - 合成文書: 専用の `source_id`(`it-search-` 始まり)で検索インデックスのエイリアスへ直接書き、`finally` で削除(SC 13.3)。後続の AIT-92・93 に影響を残さない。
   - CI の API 結合テストジョブでも Search のシナリオが動く(`apps/api/.*` の変更で `it_components={"api"}`。`.github/scripts/ci_changes.py:115-121`)。5 MiB 級・429 の観察は CI に載せない。
5. **実測(合否なし)**: `tests/integration/api/test_85_search_measurements.py`。環境変数 `LORELEY_IT_SEARCH_MEASURE=1` のときだけ動き、それ以外は skip(スクリプト・CI はこの変数を渡さない)。手元で `--keep` のスタックなどで実行し、観測値は `[observed]` で出力。手順を記録して再現できるようにする。
6. **結果の記録先**: 新規 `docs/v0.x/test-results/search-api-integration.md`。結合テストの通常の結果と実測を別の章に。Admin の結果文書には AIT-92 に Search の確認を足したことを1行だけ追記。
7. **`_source` の絞り込み**: SEP-01 は SAA-P-6 どおり `excludes: ["content"]`。SAA-U-7(`includes` と highlight の併用)は結合テストで確かめて記録するだけ。切り替えない。
8. **実装担当**: `code-implementer` が1フェーズずつ。メインは P0、P6 の実行・実測、P8 の PR・CI、作業記録と `STATUS.md`。レビューは実装担当と別のエージェント。

## 3. 設計書の「案」の一覧と採用内容(本プランの承認対象)

いずれも設計書の案どおりに採用する。

| # | ID | 採用する内容 | 出典 |
| --- | --- | --- | --- |
| 1 | SAA-P-5 | Search 用 Reader(`OpenSearchDocumentsReader`)と Protocol(`DocumentsReader`: `search(body)`・`get(document_id, fields)`)を新設。`_score`・`highlight` を保持する `parse_scored_search` を足し、SEP-02 の `get` は `reading.fetch_documents` を再利用。`READER_FILES` に登録。`EXPECTED_FIELD_TYPES` に `title`・`summary`・`content`(text)と `source_updated_at`(date)を足し、`text` 型・`index_options: offsets` の検査を追加。名前に書き込みを表す語を含めない | SC 3.5、SD' 4.8・6 |
| 2 | SAA-P-6 | `_source`: SEP-01 は `content` を除外(`excludes`)。SEP-02 は必要項目を `source_includes` で列挙 | SC 3.3 |
| 3 | SAA-P-7 | クエリ組み立ては `search.query` の公開の純粋関数 `build_search_body`。Reader は実行・検証・失敗の分類だけ | SC 3.5・4.1 |
| 4 | SAA-P-8 | クエリ dict の形: `filter`(`terms`)+ `must`(`multi_match` の `cross_fields`・`operator: and`)+ `should`(`phrase`)。`q` があるとき `must` を外さない。`zero_terms_query`・`highlight_query` は使わない。キーワードなしは `match_all` か `filter` のみ | SC 4.2・4.4 |
| 5 | SAA-P-12 | `sort` の値を応答に出さない。`track_total_hits: true`。`offset + limit` ≤ 10,000 は送信前に検査。`len(SEARCH_FIELDS) × 256 + 1 < 1,024` を静的テストで固定 | SC 4.8・4.9 |
| 6 | SAA-P-13 | 拡張点は4つの定数・関数(`query/fields.py`・`filters.py`・`sorting.py`・`highlight.py`)。抽象クラスなし | SC 4.10、SD' 4.6 |
| 7 | SAA-P-14 | ハイライト設定(unified・150/3/150・空のタグ)はコード定数(`query/highlight.py`) | SC 5.2 |
| 8 | SAA-P-15 | `digest` は `highlight.content` をそのまま使う。欠落・読めない値は `[]`。切り詰めない(`derivation/digest.py`) | SC 5.4 |
| 9 | SAA-P-17 (c)(d) / SAPI-P-45 (c)(d) | (c) `index_status`・`status` の未知の文字列、`connector_type` の任意の文字列は除外せずそのまま返す。(d) 除外・形の異常の ERROR ログは `services` 層。項目は `document_id`(SEP-03 は `source_id`)・`source_id`(読めたとき)・読めなかった項目名のみ。値・クエリ・本文は出さない。`extra`・`exc_info` 不使用 | S 2.6、SC 7.1 |
| 10 | SAPI-P-45 (e) | SEP-02 の `index_status` と `content` の組み合わせは S 4.2 の表どおり(`indexed` で `content` 非文字列なら 503、`extract_failed` は `content=null`、未知の値は `content` の型で分岐)。判定は `derivation/document_view.py` | S 4.2、SD' 4.6 |
| 11 | SAA-P-18 の案の部分 | SEP-03 で未知の文字列を返すこと(9 と同じ)、ログの項目・層(9 と同じ) | SC 8.2・8.5 |
| 12 | SAA-P-25 の案の部分 | api 側で OpenSearch 応答の読み込みサイズに上限を設けない | SC 10.5 |
| 13 | SAA-P-26 の実装方法 | `search` は `guarded_read` で包み、`get` は `fetch_documents` を再利用。400 のログは既存の `failed_from_exception`(`error_type` と操作名のみ)。`QueryRejectedError`・`guarded_search` は作らない | SC 10.6、SD' 4.8 |
| 14 | SAA-P-28 | セキュリティ境界は整理のみでコード変更なし。Origin 検査・CORS・認証の差し込み位置は作らない | SC 11.1 |
| 15 | SAA-P-29 | ログ: 既存の `opensearchpy` 等のロガー制限を Search にも使う。アクセスログ・4xx・エラー応答・ERROR ログに `q`・`source_ids`・`document_id`(ログ項目以外)・本文が出ないことをセンチネル値のテストで固定 | SC 11.2 |
| 16 | SAA-P-30 | `/healthz` は変えず Search の死活は含めない。負荷は `search` 区分で分離 | SC 12 |
| 17 | SAA-P-32 | 評価の入口(公開の純粋関数・定数表)だけ用意。評価データ・目標値は作らない | SC 13.8 |
| 18 | SAA-P-33 / SAM-P-15 | アーキテクチャテストを追加。依存規則 R-S1〜R-S5、SD' 6 章の許可表、自動検査の更新点 1〜8 | SC 13.9、SD' 6 |
| 19 | SAM-P-2 | パッケージ最終形: `base`・`criteria`・`query`・`derivation`・`services`・`schemas`・`routers` と直下の `app`・`dependencies`・`openapi_export`。`settings`・`crawler_mapping`・`failures` は作らない | SD' 3.1 |
| 20 | SAM-P-5 | DI: `SearchReaders`(4 Reader)・`SearchDependencies`(3 サービス)・`build_search_dependencies(runner, readers)`。時計は受け取らない | SD' 4.2 |
| 21 | SAM-P-7 の案の部分 | `main` が `BlockingRunner` を1つだけ作り Admin と Search に渡す | SD' 2.2・4.1 |
| 22 | SAM-P-9 の案の部分 | 新ファイル `infrastructure/opensearch/documents_reader.py` と `parse_scored_search`。`_parse_search` の検証部を関数に切り出して共用(挙動不変) | SD' 3.2・4.8 |
| 23 | SAM-P-11 | 応答モデル(`schemas`)はドメイン型(`base/models.py`。frozen dataclass)とは別にし、ルーターが詰め替える | SD' 4.4 |
| 24 | SAM-P-12 の案の部分 | `SourceListService` は `list_all` → `latest_by_source` → `count_by_source` を `runner.run(CATEGORY_SEARCH, …)` で直列に呼び、最初の `Failed` で打ち切る。`run_all` は使わない | SD' 4.5 |
| 25 | SAM-P-13 | `query` の拡張点は定数・関数。`build_search_body` は毎回新しい dict を返す公開の純粋関数 | SD' 4.6 |
| 26 | SAM-P-14 | `base/constants.py` には契約の数値(S 2.7)と ID の正規表現のみ。設定の仮値(重み・ハイライト・区分上限)は使う側 | SD' 4.7 |
| 27 | SAM-P-16 | テスト配置は SD' 7.1。偽物は既存 `tests/fakes/` を拡張。429 の呼び出し回数(3回)は `local_http_server` と本物の opensearch-py で数える | SD' 7.1〜7.3 |
| 28 | ルート関数名・タグ | `search_documents`(SEP-01)・`fetch_document`(SEP-02)・`list_search_sources`(SEP-03)。タグ `documents`・`sources`。Admin の `operationId` と重ならないことを `tests/server/test_search_openapi.py` で固定 | SD' 4.3・4.2 |
| 29 | `SEARCH_API_PREFIX` の置き場 | `search/app.py` に置き `search/__init__.py` から export | SD' 4.2 |

注記: SD' 5.2 の流れ図の `get_document` と 4.3 の `fetch_document` が食い違う。正は 4.3 で `fetch_document` を採る。実装時の名前変更(クラス名・ファイル名)は SD' 0 章が許す。依存の向きと置き場は変えない。

## 4. 影響範囲

### 4.1 新規

- `apps/api/src/loreley_api/search/` 一式(SD' 3.1 のツリー)
- `apps/api/src/loreley_api/infrastructure/opensearch/documents_reader.py`
- `apps/api/tests/search/` 一式
- `apps/api/tests/contract/test_search_admin_consistency.py`
- `apps/api/tests/infrastructure/opensearch/test_documents_reader.py`
- `apps/api/tests/server/test_search_openapi.py`
- `tests/integration/api/test_80_search.py`・`test_85_search_measurements.py`
- `docs/v0.x/test-results/search-api-integration.md`

### 4.2 変更

ソース:
- `apps/api/src/loreley_api/main.py:78-139`(`build_app`。`BlockingRunner` 共有、`SearchReaders`、`SubAppMount` 追加)
- `config.py:112-116`(`openapi_enabled` の区画付け替え)と `:209-248`(`ApiConfig.openapi_enabled`、`build_config`)
- `common/concurrency.py:24-35`(`CATEGORY_SEARCH`、`DEFAULT_CATEGORY_LIMITS`)
- `infrastructure/opensearch/ports.py`(`DocumentsReader`・`ScoredHit`・`ScoredPage`)
- `infrastructure/opensearch/responses.py:85-120`(検証部の切り出し、`parse_scored_search`)
- `infrastructure/opensearch/__init__.py`

テスト:
- `apps/api/tests/architecture/dependency_rules.py`(`:27`・`:40-54`・`:108`・`:111`・`:206`・`:337`・`:398`)
- `test_dependency_rules.py`(`:71`・`:107`)、`test_read_only_rules.py`(`:116`)、`test_http_rules.py`(`:330-335`)、`test_derivation_purity_rules.py`(`:21`・`:109`・`:119`・`:136`)
- `tests/contract/test_schema_contract.py`(`:26`・`:61`・`:107`)
- `tests/fakes/in_memory_readers.py`・`test_in_memory_readers_protocols.py`
- `tests/api_config.py`、`tests/common/test_concurrency.py`、`tests/test_main.py`、`tests/test_config.py`
- `tests/infrastructure/opensearch/test_responses.py`、`tests/server/test_blocking_isolation.py`

結合テストと文書:
- `tests/integration/api/support.py`、`test_90_component_failures.py`(AIT-92 に Search 確認)、`tests/integration/api/README.md`
- `apps/api/README.md`
- `docs/v0.x/test-results/admin-api-integration.md`(1行追記のみ)

行番号は SD' 10.1(2026-12-06 時点)。実装時に再確認する。

### 4.3 変更しないもの

`apps/api/src/loreley_api/admin/`、`reading.py`・`failure.py`・`connection.py`・`readonly_client.py`・`queries.py`、`apps/indexer`・`apps/web`・`.github/`・`deploy/compose/`・`scripts/`・設計書。

## 5. フェーズ

共通の検証(各フェーズ完了時。メインが自分で再実行する):

```sh
cd apps/api && uv run pytest && uv run ruff check && uv run ruff format --check && uv lock --check
```

加えて `git diff --stat <開始SHA> -- apps/api/src/loreley_api/admin/` が空であることを確認する。

### P0: 準備(メイン)
- 作業ブランチを作り開始 SHA を記録。ベースラインの共通検証を実行。
- SAPI-U-13 の下調べ: Indexer の `title` 書き込み経路(NFC 化の有無)を読み、作業記録に残す。
- 成果物: 作業記録(開始 SHA・ベースライン結果)

### P1: 既存コードの基盤変更(code-implementer)
- `config.py`: `ApiConfig.openapi_enabled`・`build_config`・区画付け替え(名前・既定・挙動は変えない)
- `common/concurrency.py`: `CATEGORY_SEARCH` を16で追加
- テスト更新: `tests/api_config.py`、`test_concurrency.py`、`test_config.py`
- 検証: 共通検証が通る。Admin のテスト期待値に差分なし。依存: P0。並列不可。

### P2: infrastructure の `documents_reader`(code-implementer)
- `ports.py`: `DocumentsReader`・`ScoredHit`・`ScoredPage`
- `responses.py`: `_parse_search` 検証部の切り出し(挙動不変)と `parse_scored_search`
- `documents_reader.py`: `search` は `guarded_read` で包み、`get` は `fetch_documents`
- `__init__.py` export、偽物(`in_memory_readers.py` に `DocumentsReader` の偽物と `OPERATIONS`)、Protocol 適合テスト、`READER_FILES` 登録
- `test_documents_reader.py`: 検索・取得・応答検証・`found=false` → `Ok(None)`・文書ごとの `error` → `Failed`・400 → `Failed`(ログに値が出ない)・429 で呼び出し3回(`local_http_server`)。`test_responses.py` 追加
- 検証: 共通検証。既存 `test_responses.py` が変更なしで通る。依存: P1。直列を既定(同じ作業ツリーで全件テストが途中状態を拾うため)。

### P3: search の純粋層(code-implementer)
- `search/base`(constants・models・violations・errors)、`search/criteria`(keyword・search・fetch。違反をすべて集める)、`search/query`(fields・filters・sorting・highlight・builder)、`search/derivation`(digest・document_view・slice・source_summary)、空の `search/__init__.py`
- アーキテクチャテスト更新: `dependency_rules.py`(`FEATURE_PACKAGES`、`SEARCH_SUBMODULES`・`SEARCH_DIRECT_FILES`、`module_of`、許可表全行、R-S1 の `common.http`・`fastapi`・`starlette` 禁止)、`test_dependency_rules.py`(期待値全辺と合成ソース負例)、`test_derivation_purity_rules.py`(キーを相対パス化、4ディレクトリ対象、キー数 = ファイル数の検査)
- 契約テスト: `test_schema_contract.py` に `search_bodies()`、`SORT_PSEUDO_FIELDS`、`^重み` を除いた `multi_match.fields` 照合、`highlight.fields` と `index_options: offsets` 検査、`_source.excludes` 検査、`EXPECTED_FIELD_TYPES` 追加
- テスト: `tests/search/{base,criteria,query,derivation}`。観点は SC 13.1・13.7、`max_clause_count` の静的検査、S 2.7 との数値一致
- 検証: 共通検証。Admin 純粋性検査の対象ファイル(10件)が変わっていない。依存: P1(P2 の後)。

### R-A: レビュー区切り A(5.1)— P2・P3 完了後

### P4a: search の services(code-implementer)
- `services/document_search.py`・`document_fetch.py`・`source_list.py`、`Result` → ドメイン例外の写像、行の除外と ERROR ログ、SEP-02 の形の異常 → `SearchUnavailableError` と ERROR ログ、`runner.run(CATEGORY_SEARCH, …)`
- テスト: `tests/search/services`(`InlineRunner` と偽物 Reader)、`tests/contract/test_search_admin_consistency.py`(同じデータで Admin EP-01 と SEP-03 の `document_count`・`last_completed_at`・`last_crawl` が一致)
- 検証: 共通検証。ログ AST 検査(`test_logging_calls.py`)が自動で対象にしている。依存: R-A 完了。

### P4b: search の HTTP 層と入口(code-implementer)
- `schemas`(documents・sources・errors)、`routers`(`request_input`・`api_errors`・`documents`・`sources`・`__init__`)、`app.py`(`create_search_app`。OpenAPI 調整は複製)、`dependencies.py`、`openapi_export.py`、`search/__init__.py` export、`test_http_rules.py` の期待ファイルに `search/app.py` 追加
- テスト: `tests/search/routers`(各 EP の入出力、S 3.6・4.5 の対応表の全行、400 の並び、404、503、S の JSON 例15ブロックとの往復、SEP-03 応答のキー集合)、`test_app.py`、`test_openapi.py`(`operationId`・タグ・integer 型・422 なし・調整の冪等性・失敗後再試行・書き出しの口)、機密センチネル(SC 13.5)
- 検証: 共通検証。依存: P4a。

### P5: `main` への組み込み(code-implementer)
- `main.build_app`: `BlockingRunner` を1つにし、`SearchReaders` を既存の読み取りクライアントに結ぶ。`SubAppMount(SEARCH_API_PREFIX, …)` を足す
- テスト: `test_main.py`(Search の組み立て、共有クライアントが停止時に1度だけ閉じられる)、`tests/server/test_search_openapi.py`(両サブアプリ同時応答・404/405・`Cache-Control`・OpenAPI 分離と既定無効・`operationId` 非重複)、`test_blocking_isolation.py`(`search` 区分を飽和させても `/healthz` と Admin が応答)
- 追加検証: 共通検証。`python -m loreley_api.search.openapi_export <scratchpad の一時パス>` が動く(コミットしない)。`python -m loreley_api.admin.openapi_export` の出力が開始 SHA 時点と一致(CI `openapi` ジョブの前提)
- 依存: P4b。

### R-B: レビュー区切り B(5.1)— P4a〜P5 完了後

### P6: 結合テストと実測(code-implementer が書き、メインが実行)
- `support.py`: Search クライアントと合成文書の投入・削除ヘルパ(アプリのコードは import しない)
- `test_80_search.py`(SIT-80〜): SC 13.3 の観点。AND・`cross_fields`・フレーズ(`東京都` と `京都`、`経理 手順`)、キーワードなしの並び、`source_ids`、`total` の正確さ、`offset + limit` の 10,000 と 10,001、digest がプレーン文字列・`extract_failed` は `[]`、取得(全文・範囲・範囲外・`extract_failed`・404)、SEP-03 と直読み・Admin EP-01 の一致、実パイプラインのスモーク1本。SAA-U-6・7・8 は `[observed]` 出力
- AIT-92 の停止区間に Search 3 EP が 503 `retryable=true` の確認を追加
- `test_85_search_measurements.py`(既定 skip)、結合テスト README 更新
- 実行(メイン): (1) ポート 9200・8000・8001・8080・8090 の占有を確認。別プロジェクトの Fess などが使っていれば止めずユーザーに確認。(2) test-reviewer の変異確認が動いていないことを確認。(3) `caffeinate -i scripts/run-api-integration-test.sh` で全件実行。(4) 実測: `--keep` のスタックで `LORELEY_IT_SEARCH_MEASURE=1` を付けて実行。5 MiB 級(日本語・ASCII。当たり位置は先頭・中央・末尾)、キーワードなし+ハイライト、`limit=100` 最悪ケース、429 の有無・頻度、`search` 区分16とプール16の取り合い。メモリに余裕がなければ件数を下げて記録。(5) 終了後 `down -v` で後始末
- 成果物: テストコード、`docs/v0.x/test-results/search-api-integration.md`
- 検証: 全件 passed、既存 AIT も通る、IT の ruff 検査、実行後に `loreley-it` のコンテナ・ボリュームが残っていない
- 依存: R-B 完了。並列不可(結合テストは排他ロックあり、変異確認とも並行しない)。

### P7: README 更新と確認事項の整理(code-implementer。小さければメインが直接)
- `apps/api/README.md`: 冒頭(Search API 提供、MCP は未実装、参照先を最新版に)、1章に `search`、3章に3 EP の表、5章の `OPENAPI_ENABLED` を共通区画へ、6章に `/api/search/v1/openapi.json` と `python -m loreley_api.search.openapi_export`(生成物はコミットしない)、7章に依存規則・アーキテクチャテスト1行、2章に Search も認証なしで同じ公開範囲に載ること
- 確認事項整理(メイン): HO-90、SAM-U-1・3・5、SAA-U-1・3・6〜9、SAPI-U-12 (a)・U-13
- 検証: README の内容を実際の挙動と突き合わせる。依存: P6。

### R-C: レビュー区切り C(5.1)— P6・P7 完了後

### TR: タスクレビュー(7 章)

### P8: PR と CI(メイン)
- push して PR を作成。本文に範囲・案の一覧の承認・実測の記録先・範囲外を書く
- `ci-result` 成功まで確認。失敗したら README「CI」の手順でログと成果物を調べ、修正コミットを足す
- CI で動くもの: api の Python、`openapi`(Admin 再生成との差。Search は対象外)、API の結合テスト
- マージはユーザー。依存: TR 完了。

## 5.1 レビューフェーズ

区切りを3つ(R-A・R-B・R-C)にし、それぞれで `code-reviewer` と `test-reviewer` を使う。最後にまとめると差分が数十ファイルで見落としが増え、フェーズごとでは重い。Admin のタスクと同じ粒度。`code-reviewer` を省略しない理由は、ログ・エラーに `q`・本文を出さない機密要件(SAA-K-6)と読み取り専用の保証があるため。

実行順(メモリの運用上の注意を反映):
1. `code-reviewer` を先に完了させる。
2. 次に `test-reviewer`。変異確認を許可する場合は、code-reviewer・結合テスト・Docker ビルドと並行させない。
3. 変異確認を許可しない場合に限り、2つを並列にしてよい。
4. test-reviewer に変異確認を依頼するときは `/bin/rm -f`・`/bin/cp -f` を使い、終了時に md5 か `git diff` で元に戻したことを確認して報告させる。

| 区切り | 時点 | 対象(比較基準) | 重点 |
| --- | --- | --- | --- |
| R-A | P2・P3 完了後 | 開始 SHA から P3 完了コミット | 読み取り専用(R-S5)、`responses.py` 切り出しが挙動を変えていないこと、`fetch_documents` 再利用、クエリ dict が SC 4.2 と一致、`q` の NFC と長さ判定、切り出しのコードポイント単位、`index_status` と `content` の組み合わせ、依存規則・純粋性検査(相対パスキー化で Admin の検査が弱まっていないこと)、契約テスト追加で Admin の不変条件が弱まっていないこと |
| R-B | P5 完了後 | R-A 完了(指摘対応含む)から P5 完了 | サービスの HTTP 非依存、失敗の写像(400 含め 503)、行の除外と ERROR ログ項目(値・クエリなし)、400 違反の列挙と並び(S 2.4)、応答モデルと S の一致、OpenAPI(422 除去・integer 型・`operationId`・分離)、`main` の組み込み(クライアントを増やさない・1度だけ閉じる)、`search` 区分による負荷分離、Admin への影響なし |
| R-C | P7 完了後 | R-B 完了から P7 完了(必要なら開始 SHA からの全体も参照) | 結合テストの正しさ(独立計算・合成文書の後始末・AIT-92 追加で Admin の期待値が変わっていない・CI で不安定にならない)、実測テストが既定で skip、README の正確さ、test-results 記録の妥当性 |

- 渡す文脈: タスク名、`STATUS.md`、0000・0001・本プラン・該当フェーズの作業記録、対象ファイル一覧、比較基準 SHA、設計書 S・SC・SD' の該当章。
- web-ui-reviewer は省略(Web UI の変更なし)。document-reviewer は省略(設計書を変更しない。README・test-results・結合テスト README は R-C の code-reviewer が実装と突き合わせる)。契約の食い違いで設計書を v0.2 に改訂する場合だけ、`system-designer` の後に `document-reviewer` を足す。

## 5.2 レビュー指摘への対応

- Critical / Important: `code-implementer`(レビュアーと別)が修正し、共通検証をやり直し、同じレビュアーで再レビュー。「指摘なし」か「解消済み」になるまでその区切りを完了にせず次へ進まない。
- Suggestion / Nitpick: 対応するか判断し、理由を作業記録に残す。
- 契約に関わる指摘(応答の形・エラー code・数値)はユーザーに確認。設計書の改訂が要るときは `system-designer`。
- 指摘対応ごとに作業記録と `STATUS.md` を更新。

## 6. PR の分割方針とブランチ運用

**推奨は1本**(ブランチ `feature/20261207-implement-search-api`、フェーズごとのコミット)。

1. 既存コードへの変更(P1・P2)だけでは利用者がなく、単独マージの価値が小さい。
2. アーキテクチャテストの固定値は `search` パッケージと同時でないと整合しない。分けると中間 PR 用の仮の固定値が要る。
3. Admin API 実装タスク(PR 1本)の前例と同じ。レビューは3区切りで分割済み。
4. CI の API 結合テストは PR ごとに走るので、分けると実行回数が増える。

代替: 2本に分けたい場合は承認時に指示してもらう。R-B の区切りで、1本目が P1〜P5(結合テストなし)、2本目が P6・P7。

ブランチ運用: `main` へ直接 push しない。必須チェックは `ci-result`。エージェントはマージしない。作業中に `main` が進んだ場合は PR 作成前に取り込む(rebase か merge は状況で判断し作業記録に残す)。

## 7. タスクレビューフェーズ

- **実施する**。理由: 実装フェーズが多く複数セッションにまたがる見込みで、案を一括承認する運用の妥当性(案と違う形にした箇所の記録漏れ)を確認する必要がある。
- 時期: R-C 完了(指摘対応と作業記録含む)の後、P8 の PR 作成前。
- 担当: `task-reviewer`。`agent_tasks/20261207_implement_search_api/` 配下すべてと、開始 SHA から HEAD までの差分を渡す。
- 観点: 0000・0001・本プランと実際の変更・作業記録の突き合わせ、3章の案と実装の一致(違う形にした箇所の記録)、範囲外の混入なし(Admin のコード・Indexer・`apps/web`・`.github`・compose・設計書)、実装時確認事項・HO-90 の記録、実測の記録、完了チェックリスト。
- 指摘対応: Critical / Important は該当工程に差し戻して修正し再度 `task-reviewer`。Suggestion / Nitpick は判断して作業記録に残す。「指摘なし」か「解消済み」になるまで完了にしない。

## 8. テスト方針

- 主体: 外部システムなしの単体テストとアプリ全体のテスト(`TestClient`)。偽物は SD' 7.2 の方針で既存 `tests/fakes/` を拡張。
- 観点の配置: SC 13 章の観点を SD' 7.3 の対応表どおりに置き、各フェーズの作業記録に満たした観点を書く。
- 機密: `q`・`source_ids`・`document_id`・本文をセンチネル値で確認し、応答本文と `caplog` の両方に出ないことを確かめる。
- アーキテクチャテスト: 実ソースの検査と合成ソースの自己テスト(負例が空振りしない)の両方。
- 結合テスト: 実 OpenSearch でクエリの意味・ハイライト・取得・SEP-03 の一致・障害時の 503 を確かめる。
- 実測: 合否なしで記録のみ。

## 9. リスクと留意点

| リスク | 対策 |
| --- | --- |
| ポート 9200 を別プロジェクト(Fess など)が使っている | P6 の前に `lsof` などで 9200・8000・8001・8080・8090 を確認。使われていれば止めずユーザーに確認。単体テストのフェーズは外部に依存しないので進められる |
| test-reviewer の変異確認中に結合テストの Docker ビルドが変異ソースを取り込む、または code-reviewer が変異中のソースを読む | 変異確認と、結合テスト・Docker ビルド・code-reviewer を並行させない。code-reviewer → test-reviewer の順。変異確認後は md5 か `git diff` の一致報告を受けてから結合テストを回す |
| サブエージェントの `rm`・`cp` が対話エイリアスで止まる | 依頼文に `/bin/rm -f`・`/bin/cp -f` を明記。完了通知後 `ps aux \| grep -E " cp \| rm \| mv "` で止まったコマンドがないか確認 |
| サブエージェントの報告が届かない・不正確 | 新規には「SubagentHandback で1回だけ」、再開したサブエージェントには「テキストで返信」と指示。報告に頼らずメインが共通検証を再実行 |
| `responses.py` の切り出しで Admin の挙動が変わる | 既存 `test_responses.py` と Admin のテストを変更せずに通す。R-A の重点 |
| 純粋性検査のキーの相対パス化で Admin の検査が静かに外れる | キー数 = ファイル数の検査と、Admin の10件の対象が変わらないことの検査を足す |
| 合成文書が後続の AIT(AIT-92・93)や CI を乱す | 専用 `source_id` を使い `finally` で削除。`test_80` の後の AIT が全件通ることを確認 |
| 5 MiB 級の実測で OpenSearch がメモリ不足、429 が続いてスタックが不安定 | 実測は CI の外で全件実行の後に別起動で行う。件数を段階的に増やし、不安定なら件数を下げて記録。実測後は `down -v` で作り直す |
| CI の API 結合テストが長くなる・不安定になる | Search のシナリオは数分以内。反映待ちは既存の `poll_until`(上限つき)。CI 失敗はログと成果物で原因を調べる |
| 実行中にホストがスリープして IT が失敗 | `caffeinate -i` を付ける |
| 実装中に契約の食い違い(S の JSON 例と実挙動の差など) | 契約に関わるものはユーザーに確認し、必要なら `system-designer` で v0.2。それ以外は作業記録に残して進める |
| `title` が NFC で索引されていない(SAPI-U-13) | 報告のみ。修正は別タスク(Indexer は変えない) |
| ロールバック | 変更は作業ブランチ内のみ。PR をマージしなければ `main` に影響しない。結合テストのスタックは `down -v` で戻る |

## 10. 実装時に確認して作業記録に残す事項(結論が契約を変える場合だけユーザー確認)

- SAM-U-1: 違反の並べ替えの細部。同じパラメータで `type` と `range` が両方出ないこと
- SAM-U-3: SEP-03 応答のキー集合と、`source_id` が `record_id` から取れること
- SAM-U-5: 結合テストの扱い(2.2 の 4〜6 の既定で進め、結合テスト README に書く)
- SAA-U-1 / SAPI-U-5: 再インデックス中の挙動。結合テストで確認できなければ未検証として記録
- SAA-U-3 / SAPI-U-13: `title` の NFC
- SAA-U-6: 結合文字・絵文字と `max_clause_count`
- SAA-U-7: `includes` と highlight の併用
- SAA-U-8 / SAPI-U-6: uvicorn の URL 長
- SAA-U-9 / SAPI-U-12 (a): 不正な UTF-8 のパーセント符号化。単体テストで Starlette の挙動を固定して記録
- SAA-U-4・5・10 と HO-83: P6 の実測で扱う
- HO-90: P7 で確認

## 11. 未解決事項

- ユーザー判断が要る分岐はない。PR を2本に分けるかは承認時の指示があれば変更(既定は1本)。

## 承認を求める点

- 3章の案の一覧(29行)
- 2.2 の 4〜7(結合テストの置き方・AIT-92 への追加・実測テストの置き方・SEP-01 は `excludes` のまま)
- 6章(PR は1本)
