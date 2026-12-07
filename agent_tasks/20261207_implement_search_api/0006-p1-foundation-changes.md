# 0006 P1 既存コードの基盤変更

日付: 2026-12-07
プラン: 0002 + 0003 + 0004(P1)。実装担当: code-implementer。検証: メインが再実行。

## 実施内容

- `config.py`: `Settings.openapi_enabled`(名前・既定 False・環境変数は変更なし)を「Admin API 固有」区画から新設の「共通(Admin API・Search API)」区画へ移した。`ApiConfig.openapi_enabled` を追加し、`build_config` で `settings.openapi_enabled` を詰める。`AdminSettings.openapi_enabled` は残し、同じ値を両方に詰める(SD' 3.2・4.1)。
- `common/concurrency.py`: `CATEGORY_SEARCH = "search"` を追加し、`DEFAULT_CATEGORY_LIMITS` に 16(仮値。実測で見直す)で追加した。
- テスト: `tests/api_config.py`(`openapi_enabled=False`)、`tests/common/test_concurrency.py`(固定値を search 込みに更新。区分の枠の分離テストに (search, opensearch) の2組を追加)、`tests/test_config.py`(既定値・環境変数上書きの assert 追加と、`config.openapi_enabled` と `config.admin.openapi_enabled` が一致する新規テスト)。

## 変更したファイル(すべて apps/api)

- `src/loreley_api/config.py`、`src/loreley_api/common/concurrency.py`
- `tests/api_config.py`、`tests/common/test_concurrency.py`、`tests/test_config.py`

## 判断・設計上の理由

- 設計書 SD' 3.2・4.1 のとおり。`main.py` は P1 では変更しない(Admin は従来どおり `config.admin.openapi_enabled` を受け取る)。
- 区分の枠の分離テストに search を足したのは、新しい区分も Admin の `opensearch` の枠を食わない性質を確かめるため(同じファイル内の追加)。

## 検証(メインが再実行)

| 検証 | 結果 |
| --- | --- |
| `uv run pytest -q` | 3946 passed(ベースライン 3941 + 5。skipped・failed なし) |
| `uv run ruff check` | All checks passed |
| `uv run ruff format --check` | 260 files already formatted |
| `uv lock --check` | 差分なし |
| `git diff <開始SHA> -- apps/api/src/loreley_api/admin/` | 空 |

## 未対応事項・次にやること

- P2(infrastructure の `documents_reader`)を code-implementer に依頼する。
