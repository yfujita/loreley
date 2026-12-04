# 0005 Admin API の実装と単体テスト(フェーズ2)

日付: 2026-12-04

## 実施した作業

code-implementer が、承認済みプラン 0002 のフェーズ2として、EP-05 の任意クエリ `rerun_of` の検証と 409 `delete_rerun_not_allowed` を実装した(B v0.4 3.5 の P4 の順序どおり)。

## 変更したファイル(`apps/api/`)

- `src/loreley_api/admin/base/codes.py`・`base/errors.py`・`schemas/errors.py`: `ErrorCode.DELETE_RERUN_NOT_ALLOWED`、固定メッセージ `"the delete job cannot be rerun in the current state"`、生成関数 `delete_rerun_not_allowed()`(409、retryable=false、details なし)、`STATUS_OF_CODE`
- `src/loreley_api/admin/routers/request_input.py`: 依存関係 `read_rerun_of`(空・`_is_valid_job_id` 違反は 400 `invalid_request`、`rerun_of`/`format`)
- `src/loreley_api/admin/routers/sources.py`: EP-05 の許可クエリを `{"rerun_of"}`、`responses` に 409・503 を追加
- `src/loreley_api/admin/derivation/delete_rerun.py`(新規): 純関数 `is_rerunnable_delete_job`(`derivation/rerun.py` は未変更)
- `src/loreley_api/admin/services/source_commands.py`: `start_delete(source_id, rerun_of=None)`、`_verify_delete_rerun`(設定 `mget` → deleting 確認(`source_condition_of`)→ `latest_by_source` → 純関数)。失敗は 503、設定なしは 404、不成立は 409。いずれも Crawler に送らない。`rerun_of` なしは従来どおり Reader を読まない
- `src/loreley_api/admin/dependencies.py`: サービスに `sources`・`jobs`・`runner` を渡す
- `README.md`: EP-05 の説明を新仕様に更新(仕様書参照を v0.2 → v0.4。指示にない小変更。EP-05 の新仕様は v0.4 にしかないため)
- テスト: `tests/admin/derivation/test_delete_rerun.py`(新規)、`tests/admin/services/test_source_commands.py`、`tests/admin/routers/test_source_commands.py`、`tests/admin/base/test_errors.py`、`tests/admin/test_openapi.py`、`tests/admin/write_requests.py`

## 判断・設計上の理由

- 設定の読み取りは `fields=["status"]` に絞った。`deleting` の確認は既存の `source_condition_of` をサービス側で使い、設定が `deleting` でなければジョブを読まない 2 段階を保つ(読めない値は `active` 扱いで 409)
- `rerun_of` の OpenAPI の型は FastAPI の生成のまま `anyOf[string, null]`(EP-09 の `source_id` と同じ扱い)
- 孤立サロゲートの形式違反は URL 経由では再現できない(デコード後に置換文字)ため HTTP テストに含めていない。判定は既存の `_is_valid_job_id` と同じ

## 検証

- code-implementer: `uv run pytest` 3941 passed、`ruff check`・`ruff format --check` OK。変異確認(サービスの検証分岐を無効化)で新テスト 34 件が失敗することを確認し元に戻した
- メインエージェントが再実行: `uv run pytest -q` 3941 passed、`ruff check` All checks passed、`ruff format --check` 260 files already formatted。`git status` で変更は `apps/api` と新規設計書のみ(docs 既存・apps/web・tests/integration は未変更)
- メインエージェントが `source_commands.py` の差分と `delete_rerun.py` を読み、P4 の順序・「失敗なら中継しない」が設計どおりであることを確認

## 未対応事項・次にやること

- フェーズ5(設計書への実装結果の反映): 409 の message 固定文、モジュール名 `derivation/delete_rerun.py`・関数名 `is_rerunnable_delete_job`、設定読み取りを status に絞ったことを B v0.4 3.5・HO-70 に反映する
- フェーズ3(OpenAPI 再生成と Web UI)、フェーズ4(結合テスト)に進む
