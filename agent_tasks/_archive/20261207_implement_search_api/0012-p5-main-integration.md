# 0012 P5 main への組み込み

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P5)。実装担当: code-implementer。検証: メインが再実行。

## 実施内容

- `main.build_app`: `BlockingRunner()` を 1 つだけ作って Admin(`build_admin_dependencies(runner=runner)`)と Search(`build_search_dependencies(runner=runner, readers=…)`)の両方に渡す。`SearchReaders` は既存の読み取りクライアント `opensearch.client` を共有して作る(documents は `OpenSearchDocumentsReader`、sources・jobs・search_index は Admin と同じクラス・同じ索引名で新しく作成。Admin の `AdminReaders` は流用しない)。`SubAppMount(SEARCH_API_PREFIX, create_search_app(search_dependencies, openapi_enabled=config.openapi_enabled))` を mounts に追加。Admin 側は `config.admin.openapi_enabled` のまま。`closers` に足すものはない。
- Admin のコード(`admin/`)と `search/` の src は変更なし。アーキテクチャテストは `main → search` の辺で落ちず、調整不要(P3 で許可表が入っていた)。
- テスト: `tests/test_main.py`(9 件追加: Search の 404、検索・取得・`/sources` が設定の索引名を読む、Admin と Search が同じ `BlockingRunner` を共有、停止時に共有クライアントが 1 度だけ閉じられる、組み立てで外部に接続しない、OpenAPI が既定で無効・`config.openapi_enabled=True` で Search だけ 200)、`tests/server/test_search_openapi.py`(新規 27 件。両サブアプリの同時応答、共通の挙動、OpenAPI の分離、operationId が重ならない、prefix の違い)、`tests/server/test_blocking_isolation.py`(`search` 区分を 20 並行(上限 16 + 4)で飽和させても `/healthz` と Admin の `opensearch` 読み取りが 200。実物の `BlockingRunner`・スレッド使用で約 5〜6 秒)。

## 既存テストの変更行

- `tests/test_main.py`: import 行の 1 行(`SEARCH_API_PREFIX` の追加)のみ(本体の変更なし)。`tests/server/test_blocking_isolation.py`: import 行 1 行(`Mapping, Sequence` の追加)と docstring の追記のみ。`tests/server/test_mounts.py`・`test_app.py` は変更なし(SD' 7.1 のとおり)。

## 検証

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q`(メインが再実行) | 5088 passed(P4b の 5051 + 37。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 346 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- admin/ reading.py failure.py connection.py` | 空 |
| `search.openapi_export` | 成功(16262 バイト) |
| `admin.openapi_export` が開始 SHA 時点と一致 | **バイト一致**(`git archive` で開始 SHA の `apps/api/src` を scratchpad に展開し `PYTHONPATH` で実行して `cmp`。展開先は削除済み。CI の `openapi` ジョブ(`gen-api-check`)が通る前提を満たす) |
| 実装担当による変異確認 | `document_search.py` の区分を `CATEGORY_OPENSEARCH` に変えると飽和テストが落ちる。元に戻した |

## 満たした SC 13 の観点

13.4(両サブアプリの同時応答、OpenAPI の分離、`search` 区分の飽和で `/healthz` と Admin が進む、Admin のコードが無変更で既存テストが変更なしで通る)。

## 未対応事項・次にやること

- R-B レビュー(P4a〜P5。比較基準 c18da23 から HEAD): code-reviewer → test-reviewer。
